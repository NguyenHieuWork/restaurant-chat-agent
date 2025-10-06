"""最小限のセッション管理機能"""

import asyncio
import json
import logging
import uuid
from datetime import datetime

from livekit import rtc
from livekit.agents import JobContext
from livekit.agents.cli import cli
from livekit.rtc import Participant

from app.core.config import Settings
from app.core.infrastructure.db.dynamodb_client import SessionDynamoClient
from app.core.infrastructure.repositories.call_session_repository import CallSessionRepository
from app.core.infrastructure.repositories.menu_cache_repository import MenuCacheRepository
from app.core.infrastructure.repositories.menu_item_cache_repository import MenuItemCacheRepository
from app.core.infrastructure.repositories.store_repository import StoreRepository
from app.core.infrastructure.repositories.temporary_hours_cache_repository import TemporaryHoursCacheRepository
from app.core.logging.setup import SessionLoggerAdapter
from app.core.models.call_session import (
    CallSession,
    ConversationHistory,
    ConversationState,
    SpeakerType,
)
from app.core.models.call_session_external_data import ExternalData, LiveKitData
from app.core.models.common import SessionState
from app.core.models.session import SessionUserData
from app.core.models.store import StoreInfo
from app.core.services.business_hours_calculator import BusinessHoursCalculator
from app.core.services.slack_notification_service import SlackNotificationService
from app.core.services.transfer_service import TransferService
from app.session.loaders.menu_item_loader import MenuItemLoader
from app.session.loaders.menu_loader import MenuLoader
from app.session.loaders.temporary_hours_loader import TemporaryHoursLoader
from app.tools.common.transfer_tools import TransferTools


class SessionManager:
    """セッション管理クラス

    エージェント間で共有されるセッションデータの管理と、
    必要なリポジトリの初期化を行う。
    """

    def __init__(self, ctx: JobContext, settings: Settings):
        self.ctx = ctx
        self.room = ctx.room
        self.session_id = str(uuid.uuid4())
        self.userdata: SessionUserData | None = None
        self._participant: Participant | None = None
        self.settings = settings

        # セッションID付きのロガーを作成
        base_logger = logging.getLogger(__name__)
        self.logger = SessionLoggerAdapter(base_logger, self.session_id)

        # リポジトリは後で初期化（店舗情報が必要なため）
        self.menu_repository = None
        self.temporary_hours_repository = None
        self.menu_item_cache_repository = None

        # 転送ツールは後で初期化（店舗情報が必要なため）
        self.transfer_tools: TransferTools | None = None

        # 会話履歴記録用（ADR-003に従ったメモリベース記録）
        self._current_session: CallSession | None = None
        self._conversation_histories: list[ConversationHistory] = []
        self._session_start_time: datetime | None = None

        # DynamoDBリポジトリ
        dynamo_client = SessionDynamoClient()
        self.session_repository = CallSessionRepository(dynamo_client)
        self.store_repository = StoreRepository(dynamo_client)

        # Slack通知サービスの初期化（暫定）
        self.slack_service = SlackNotificationService(
            webhook_url=settings.slack_webhook_url, channel_name=settings.slack_channel_name
        )

    async def initialize(self) -> SessionUserData:
        """セッションを初期化"""
        # SessionUserDataの作成
        self.userdata = SessionUserData(session_id=self.session_id)

        # 店舗情報の設定
        await self._initialize_store_info()

        # 店舗情報の必須チェック
        if not self.userdata.store_info:
            self.logger.error("Failed to initialize store info - terminating session")
            raise RuntimeError("Store information is required but not available")

        # リポジトリの初期化（メニューと臨時営業時間データの読み込み）
        self._initialize_repositories()

        # 参加者接続時のコールバックを登録
        self._register_participant_callbacks()

        # 既に接続済みの参加者がいるかチェック
        try:
            # remote_participantsがある場合（本番環境）
            if hasattr(self.room, "remote_participants"):
                for participant in self.room.remote_participants.values():
                    if participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP:
                        self.logger.info(f"Found existing SIP participant: {participant.identity}")
                        await self._on_participant_connected(participant)
                        break
            else:
                # コンソールモード用のダミーデータ
                self.userdata.participant_identity = "console-user"
                self.userdata.phone_number = "+00000000000"
                self.logger.info("Running in console mode - using dummy participant data")
        except Exception as e:
            self.logger.warning(f"Could not get participants: {e}")
            # エラー時もダミーデータを設定
            self.userdata.participant_identity = "unknown-user"
            self.userdata.phone_number = "unknown"

        # セッション状態をアクティブに
        self.userdata.session_state = SessionState.ACTIVE

        # セッション開始時の処理（ADR-003）
        await self._on_session_start()

        self.logger.info(
            f"Session initialized - "
            f"Store: {self.userdata.store_info.name if self.userdata.store_info else 'None'}, "
            f"Participant: {self.userdata.participant_identity}, "
            f"Phone: {self.userdata.phone_number}"
        )

        return self.userdata

    async def _initialize_store_info(self) -> None:
        """店舗情報を初期化"""
        auth_store_id = None

        # JobContextのメタデータを確認
        if hasattr(self.ctx, "job") and hasattr(self.ctx.job, "metadata") and self.ctx.job.metadata:
            try:
                metadata = json.loads(self.ctx.job.metadata)
                auth_store_id = metadata.get("auth_store_id")
                if auth_store_id:
                    auth_store_id = int(auth_store_id)
                    self.logger.info(f"Got auth_store_id from JobContext metadata: {auth_store_id}")
            except (json.JSONDecodeError, ValueError) as e:
                self.logger.error(f"Failed to parse auth_store_id from metadata: {e}")
                raise RuntimeError(f"Invalid auth_store_id in metadata: {e}")

        # auth_store_idが取得できなかった場合の処理
        if not auth_store_id:
            # コンソールモードの場合は仮のIDを使用
            if self._is_console_mode():
                auth_store_id = 1  # コンソールモード用のデフォルトID
                self.logger.info(f"Console mode detected, using default auth_store_id: {auth_store_id}")
            else:
                self.logger.error("auth_store_id not found in JobContext metadata")
                raise RuntimeError("auth_store_id is required but not found in JobContext metadata")

        # DynamoDBから店舗情報を取得
        try:
            store_data = await self.store_repository.get_store_by_id(auth_store_id)
        except Exception as e:
            self.logger.error(f"Failed to get store from DynamoDB: {e}")
            raise RuntimeError(f"Failed to get store data for auth_store_id {auth_store_id}: {e}")

        if not store_data:
            # 店舗が見つからない場合はエラー
            self.logger.error(f"Store not found for auth_store_id: {auth_store_id}")
            raise RuntimeError(f"Store not found for auth_store_id: {auth_store_id}")

        # DynamoDBから取得したデータを使用
        self.userdata.store_info = StoreInfo(
            name=store_data.store_name,
            phone_number=store_data.forwarding_phone_number,
            cooking_time_minutes=store_data.cooking_time,
            system_time_minutes=10,  # DynamoDBには含まれていないため固定値
            takeout_start_days_offset=store_data.takeout_start_days_offset,
            takeout_end_days_offset=store_data.takeout_end_days_offset,
            delivery_store_id="cef1d889-d458-4c7e-9b79-38693f9225fc",  # TODO: 動的に変更する必要あり
        )

        # auth_store_idを保存
        self.userdata.auth_store_id = store_data.auth_store_id

        self.logger.info(
            f"Store info loaded from DynamoDB: {store_data.store_name} (auth_store_id: {store_data.auth_store_id})"
        )

    def _is_console_mode(self) -> bool:
        """コンソールモードかどうかを判定"""
        if cli.CLI_ARGUMENTS is not None:
            return bool(getattr(cli.CLI_ARGUMENTS, "console", False))
        return False

    def _initialize_repositories(self) -> None:
        """各リポジトリを初期化"""
        store_id = self.userdata.store_info.delivery_store_id

        # 1. 店舗データを読み込み
        menu_loader = MenuLoader()
        temp_hours_loader = TemporaryHoursLoader()

        try:
            menus = menu_loader.load_by_delivery_store_id(store_id)
            if not menus:
                self.logger.warning(f"No menu data found for store {store_id}, using empty menu list")
                menus = []
        except Exception as e:
            self.logger.error(f"Failed to load menu data: {e}")
            # メニューデータの読み込みエラーは継続可能とする
            menus = []

        try:
            temporary_hours = temp_hours_loader.load_by_delivery_store_id(store_id)
        except Exception as e:
            self.logger.error(f"Failed to load temporary hours data: {e}")
            # 臨時営業時間データの読み込みエラーは継続可能とする
            temporary_hours = []

        # 2. 各リポジトリを初期化（読み込んだデータを渡す）
        self.menu_repository = MenuCacheRepository(store_id=store_id, menus=menus)
        self.temporary_hours_repository = TemporaryHoursCacheRepository(
            store_id=store_id, temporary_hours=temporary_hours
        )
        self.logger.info(f"Repositories initialized - Menus: {len(menus)}, Temporary hours: {len(temporary_hours)}")

        # 3. MenuItemCacheRepositoryの初期化（商品注文処理用）
        menu_item_loader = MenuItemLoader()

        try:
            menu_items = menu_item_loader.load_items_with_hierarchy(store_id)
            if not menu_items:
                self.logger.warning(f"No menu items found for store {store_id}, using empty item list")
                menu_items = []
        except Exception as e:
            self.logger.error(f"Failed to load menu items: {e}")
            # メニューアイテムの読み込みエラーは継続可能とする
            menu_items = []

        self.menu_item_cache_repository = MenuItemCacheRepository(menu_items)
        self.logger.info(f"MenuItemCacheRepository initialized with {len(menu_items)} items")

        # 4. 転送ツールの初期化
        self._initialize_transfer_tools()

    def _initialize_transfer_tools(self) -> None:
        """転送ツールを初期化"""
        # BusinessHoursCalculatorを作成
        business_hours_calculator = BusinessHoursCalculator()

        # 転送サービスを作成
        transfer_service = TransferService(
            settings=self.settings,
            store_info=self.userdata.store_info,
            business_hours_calculator=business_hours_calculator,
        )

        # 転送ツールを作成
        self.transfer_tools = TransferTools(
            job_ctx=self.ctx,
            transfer_service=transfer_service,
            settings=self.settings,
            store_info=self.userdata.store_info,
            menus=self.cached_menus,
            temporary_hours=self.cached_temporary_hours,
        )

        self.logger.info("Transfer tools initialized")

    @property
    def participant(self) -> Participant | None:
        """現在の参加者を取得"""
        return self._participant

    @property
    def cached_menus(self):
        """キャッシュされたメニューデータ（リポジトリから取得）"""
        if not self.userdata or not self.userdata.store_info or not self.menu_repository:
            return []
        return self.menu_repository.get_menus_by_store_id(self.userdata.store_info.delivery_store_id)

    @property
    def cached_temporary_hours(self):
        """キャッシュされた臨時営業時間データ（リポジトリから取得）"""
        if not self.userdata or not self.userdata.store_info or not self.temporary_hours_repository:
            return []
        return self.temporary_hours_repository.get_temporary_hours_by_store_id(
            self.userdata.store_info.delivery_store_id
        )

    async def _on_session_start(self) -> None:
        """セッション開始時：メモリ上でCallSessionを初期化"""
        self._session_start_time = datetime.now()

        # LiveKitデータを取得
        livekit_data = LiveKitData(
            session_id=self.session_id,
            room_name=self.room.name if hasattr(self.room, "name") else "unknown",
            participant_id=self.userdata.participant_identity or "unknown",
        )

        external_data = ExternalData(livekit=livekit_data)

        # セッション情報を初期化（店舗IDを数値に変換）
        auth_store_id = self.userdata.auth_store_id or 1  # auth_store_idがNoneの場合はデフォルト値を使用

        self._current_session = CallSession(
            session_id=self.session_id,
            auth_store_id=auth_store_id,
            caller_phone_number=self.userdata.phone_number or "unknown",
            created_at=self._session_start_time.isoformat(),
            phone_time_seconds=0,  # 終了時に計算
            conversation_state=ConversationState.UNKNOWN,  # 終了時に設定
            external_data=external_data.to_dict(),
            updated_at=self._session_start_time.isoformat(),
        )
        self._conversation_histories = []

    async def on_conversation_update(self, speaker: str, transcript: str) -> None:
        """会話中：メモリ上のリストに追加"""
        speaker_type = SpeakerType.AI if speaker.lower() == "ai" else SpeakerType.CUSTOMER

        history = ConversationHistory(
            session_id=self.session_id,
            timestamp=datetime.now().isoformat(),
            speaker_type=speaker_type,
            transcript=transcript,
        )
        self._conversation_histories.append(history)

    def _determine_conversation_state(self) -> ConversationState:
        """終了理由からConversationStateを判断"""
        if not self.userdata or not self.userdata.termination_reason:
            return ConversationState.UNKNOWN

        reason = self.userdata.termination_reason

        # TerminationReasonからConversationStateへのマッピング
        from app.core.models.common import TerminationReason

        mapping = {
            TerminationReason.ORDER_COMPLETED: ConversationState.ORDER_COMPLETED,
            TerminationReason.CONVERSATION_COMPLETED: ConversationState.CONVERSATION_COMPLETED,
            TerminationReason.TRANSFER_COMPLETED: ConversationState.TRANSFERRED,
            TerminationReason.INACTIVITY: ConversationState.INACTIVITY_TIMEOUT,
            TerminationReason.TIMEOUT: ConversationState.GLOBAL_TIMEOUT,
            TerminationReason.AGENT_ERROR: ConversationState.SYSTEM_ERROR,
            TerminationReason.USER_HANGUP: ConversationState.USER_DISCONNECTED,
        }

        return mapping.get(reason) or ConversationState.UNKNOWN

    async def _on_session_end(self) -> None:
        """セッション終了時：DynamoDBに一括保存"""
        if not self._current_session:
            return

        # 終了時の情報を設定
        end_time = datetime.now()
        duration = int((end_time - self._session_start_time).total_seconds()) if self._session_start_time else 0

        self._current_session.phone_time_seconds = duration
        self._current_session.conversation_state = self._determine_conversation_state()
        self._current_session.updated_at = end_time.isoformat()

        # 注文者名前を保存（確認済みの場合のみ）
        if self.userdata and self.userdata.customer_name_confirmed and self.userdata.customer_name:
            self._current_session.customer_name = self.userdata.customer_name

        # 注文が確定している場合のみテスト用Slack通知（fire-and-forget）
        if self.userdata and self.userdata.order_confirmed:
            asyncio.create_task(
                self.slack_service.send_test_order_notification(self.userdata, self.userdata.store_info.name)
            )

        try:
            # DynamoDBへの保存（初めての接続）
            await self.session_repository.save_session(self._current_session)

            # 会話履歴を保存
            for history in self._conversation_histories:
                await self.session_repository.save_conversation_history(history)

            self.logger.info(
                f"Session data saved: session_id={self.session_id}, "
                f"duration={duration}s, histories={len(self._conversation_histories)}"
            )
        except Exception as e:
            # エラーでも通話終了処理は継続（ベストエフォート）
            self.logger.error(f"Failed to save session data: {e}", exc_info=True)

    async def terminate(self) -> None:
        """セッションを終了"""
        if self.userdata:
            # 既に終了済みの場合はスキップ
            if self.userdata.session_state == SessionState.TERMINATED:
                self.logger.debug("Session already terminated, skipping")
                return

            # 会話履歴を保存（ADR-003に従った実装）
            await self._on_session_end()

            self.userdata.session_state = SessionState.TERMINATED
            self.logger.info("Session terminated")

    def _register_participant_callbacks(self) -> None:
        """参加者接続時のコールバックを登録"""
        try:

            async def on_participant_connected_callback(job_ctx: JobContext, participant: rtc.RemoteParticipant):
                """参加者が接続されたときに呼ばれるコールバック"""
                self.logger.info(f"Participant connected: {participant.identity}, kind: {participant.kind}")

                # SIP参加者の場合、処理を実行
                if participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP:
                    await self._on_participant_connected(participant)

            # SIP参加者のみを対象にコールバックを登録
            self.ctx.add_participant_entrypoint(
                on_participant_connected_callback, kind=rtc.ParticipantKind.PARTICIPANT_KIND_SIP
            )

            self.logger.info("Participant connection callback registered")

        except Exception as e:
            self.logger.error(f"Failed to register participant callback: {e}")

    async def _on_participant_connected(self, participant: rtc.RemoteParticipant) -> None:
        """SIP参加者が接続されたときの処理"""
        try:
            self.logger.info(f"SIP participant connected: {participant.identity}")

            # participant_identityを保存
            self.userdata.participant_identity = str(participant.identity)

            # 電話番号を抽出（形式: sip_+00000000000）
            if participant.identity.startswith("sip_"):
                phone_number = participant.identity[4:]  # "sip_"を除去
                self.userdata.phone_number = phone_number
                self.logger.info(f"Extracted phone number: {phone_number}")

            # CallSessionのparticipant情報を更新
            if self._current_session:
                self._current_session.caller_phone_number = self.userdata.phone_number
                if "livekit" in self._current_session.external_data:
                    self._current_session.external_data["livekit"]["participant_id"] = str(participant.identity)

        except Exception as e:
            self.logger.error(f"Error in participant connected handler: {e}")
