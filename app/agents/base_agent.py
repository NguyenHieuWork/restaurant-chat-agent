"""基底エージェントクラス"""

import asyncio
import logging
from abc import ABC, abstractmethod
from datetime import datetime

from livekit.agents import Agent, RunContext, WorkerOptions, function_tool

from app.core.config.settings import Settings
from app.core.logging.setup import SessionLoggerAdapter
from app.core.models.common import AgentType, TerminationReason
from app.core.models.session import SessionUserData
from app.core.services.retry_service import RetryService
from app.session.session_manager import SessionManager


class BaseRestaurantAgent(Agent, ABC):
    """レストランエージェントの基底クラス

    各エージェントが自身のプロバイダ（STT/TTS/LLM）を作成し、
    エージェント固有の設定を持つことができる。
    """

    def __init__(
        self,
        *,
        session_manager: SessionManager,
        userdata: SessionUserData,
        settings: Settings,
    ):
        # 先にインスタンス変数を設定
        self.session_manager = session_manager
        self.userdata = userdata
        self.settings = settings

        # セッションID付きのロガーを作成
        base_logger = logging.getLogger(self.__class__.__name__)
        self.logger = SessionLoggerAdapter(base_logger, userdata.session_id)

        # エージェントタイプを記録
        self.agent_type = self._get_agent_type()

        # イベント管理用のタイマー
        self._global_timer_task: asyncio.Task | None = None
        self._inactivity_timer_task: asyncio.Task | None = None
        self._last_user_input_time: datetime | None = None
        self._inactivity_reminder_count: int = 0
        self._say_callback = None  # session.sayへの参照を保持

        # タイマー設定
        self.GLOBAL_TIMEOUT_SECONDS = 20 * 60  # 20分
        self.INACTIVITY_TIMEOUT_SECONDS = 10.0  # 10秒
        self.MAX_INACTIVITY_REMINDERS = 2  # 最大リマインダー回数

        # リトライ管理サービス
        self.retry_service = RetryService()

        self.logger.info(f"{self.agent_type.value} agent initialized")

        # Agentクラスの初期化は子クラスで行う必要がある
        # 子クラスで必要な属性を初期化した後に _initialize_agent() を呼び出す

    def _initialize_agent(self) -> None:
        """Agentクラスを初期化する - 子クラスから呼び出す"""
        Agent.__init__(
            self,
            instructions=self._get_initial_prompt(),
        )

    @abstractmethod
    def _get_agent_type(self) -> AgentType:
        """エージェントタイプを返す"""
        pass

    @abstractmethod
    def _get_initial_prompt(self) -> str:
        """エージェント固有の初期プロンプトを取得"""
        pass

    def get_worker_options(self) -> WorkerOptions:
        """ワーカーオプションを返す"""
        # 基本的なオプション設定
        # Phase 1では使用しないため、必要な実装は後のPhaseで追加
        raise NotImplementedError("WorkerOptions is not used in Phase 1")

    async def on_exit(self) -> None:
        """エージェント終了時の処理"""
        self.logger.info(f"{self.agent_type.value} agent exiting - cleaning up timers")
        self.cancel_all_timers()

    # イベント管理メソッド
    async def start_session_timers(self) -> None:
        """セッションタイマーを開始"""
        # session.sayへの参照を保存
        try:
            self._say_callback = self.session.say
            # agent_state_changedイベントをリッスン
            self.session.on("agent_state_changed", self._on_agent_state_changed)
            # user_state_changedイベントもリッスン
            self.session.on("user_state_changed", self._on_user_state_changed)
            # conversation_item_addedイベントをリッスン（会話履歴記録用）
            self.session.on("conversation_item_added", self._on_conversation_item_added)
        except RuntimeError:
            raise RuntimeError("sessionが利用できません")

        # グローバルタイムアウトタイマーを開始
        self._global_timer_task = asyncio.create_task(self._global_timeout_handler())
        self._last_user_input_time = datetime.now()

        # 初回の無活動タイマーを開始
        self._inactivity_timer_task = asyncio.create_task(self._inactivity_timeout_handler())

    async def _global_timeout_handler(self) -> None:
        """20分のグローバルタイムアウト処理"""
        try:
            await asyncio.sleep(self.GLOBAL_TIMEOUT_SECONDS)
            self.logger.warning("グローバルタイムアウト（20分）に達しました")

            # タイムアウトメッセージを発話
            timeout_message = (
                "大変申し訳ございません。通話開始から20分が経過したため、"
                "お電話を終了させていただきます。"
                "大変恐れ入りますが、また再度お電話ください。"
                "それではまたのご利用をお待ちしております。"
            )

            self._say_callback(timeout_message, allow_interruptions=False)

            # 会話を終了
            await self.end_call()

        except asyncio.CancelledError:
            self.logger.debug("グローバルタイムアウトタイマーがキャンセルされました")

    async def on_user_input(self) -> None:
        """ユーザー入力時のイベントハンドラー"""
        self._last_user_input_time = datetime.now()
        self._inactivity_reminder_count = 0  # リマインダーカウントをリセット

        # 既存の無活動タイマーをキャンセル
        if self._inactivity_timer_task and not self._inactivity_timer_task.done():
            self._inactivity_timer_task.cancel()

        # 新しい無活動タイマーを開始
        self._inactivity_timer_task = asyncio.create_task(self._inactivity_timeout_handler())

    async def _inactivity_timeout_handler(self) -> None:
        """10秒の無活動タイムアウト処理"""
        try:
            await asyncio.sleep(self.INACTIVITY_TIMEOUT_SECONDS)

            if self._inactivity_reminder_count < self.MAX_INACTIVITY_REMINDERS:
                # リマインダーを送信
                self._inactivity_reminder_count += 1
                reminder_message = "申し訳ございません。お声がとおかったようなのでもう一度お伺いします。"

                self._say_callback(reminder_message, allow_interruptions=True)

                self.logger.info(
                    f"無活動リマインダー {self._inactivity_reminder_count}/{self.MAX_INACTIVITY_REMINDERS} を送信"
                )

                # 次のタイマーを開始
                self._inactivity_timer_task = asyncio.create_task(self._inactivity_timeout_handler())
            else:
                # 最大リマインダー回数に達したら終了
                self.logger.warning("無活動タイムアウト - 最大リマインダー回数に達しました")

                termination_message = (
                    "申し訳ございません。お声が聞こえなくなったようなので、"
                    "お電話を終了させていただきます。"
                    "またのご利用をお待ちしております。"
                )

                self._say_callback(termination_message, allow_interruptions=False)

                # 会話を終了
                await self.end_call()

        except asyncio.CancelledError:
            self.logger.debug("無活動タイマーがキャンセルされました")

    def cancel_all_timers(self) -> None:
        """すべてのタイマーをキャンセル"""
        if self._global_timer_task and not self._global_timer_task.done():
            self._global_timer_task.cancel()

        if self._inactivity_timer_task and not self._inactivity_timer_task.done():
            self._inactivity_timer_task.cancel()

        # イベントリスナーを削除
        self.session.off("agent_state_changed", self._on_agent_state_changed)
        self.session.off("user_state_changed", self._on_user_state_changed)
        self.session.off("conversation_item_added", self._on_conversation_item_added)

    def _on_agent_state_changed(self, event):
        """エージェントの状態変更を処理"""
        old_state = getattr(event, "old_state", None)
        new_state = getattr(event, "new_state", None)

        # エージェントがspeakingまたはthinking状態になった時
        if new_state in ["speaking", "thinking"]:
            # 無活動タイマーをキャンセル
            if self._inactivity_timer_task and not self._inactivity_timer_task.done():
                self._inactivity_timer_task.cancel()

        # エージェントがlistening状態に戻った時
        elif old_state in ["speaking", "thinking"] and new_state == "listening":
            # 無活動タイマーを再開
            self._inactivity_timer_task = asyncio.create_task(self._inactivity_timeout_handler())

    def _on_user_state_changed(self, event):
        """ユーザーの状態変更を処理"""
        new_state = getattr(event, "new_state", None)

        # ユーザーが発話を開始した時
        if new_state == "speaking":
            # 無活動タイマーをキャンセル
            if self._inactivity_timer_task and not self._inactivity_timer_task.done():
                self._inactivity_timer_task.cancel()

    # LiveKit Agentsのイベントハンドラー
    async def on_user_turn_completed(self, turn_ctx, new_message):
        """ユーザーのターンが完了した時の処理

        Args:
            turn_ctx: ターンコンテキスト
            new_message: 新しいメッセージ
        """
        await self.on_user_input()  # 無活動タイマーをリセット

    def _on_conversation_item_added(self, event):
        """会話アイテム追加イベント（AI/ユーザー両方の発話を記録）"""
        try:
            if hasattr(event, "item"):
                item = event.item
                # AIの発話を記録
                if hasattr(item, "role") and item.role == "assistant" and hasattr(item, "content"):
                    # contentが配列の場合は最初の要素を取得、文字列の場合はそのまま使用
                    content = item.content[0] if isinstance(item.content, list) else item.content
                    asyncio.create_task(self.session_manager.on_conversation_update("ai", content))
                # ユーザーの発話を記録
                elif hasattr(item, "role") and item.role == "user" and hasattr(item, "content"):
                    # contentが配列の場合は最初の要素を取得、文字列の場合はそのまま使用
                    content = item.content[0] if isinstance(item.content, list) else item.content
                    asyncio.create_task(self.session_manager.on_conversation_update("customer", content))
        except Exception as e:
            self.logger.error(f"会話履歴記録でエラー: {e}", exc_info=True)

    # 共通のfunction_toolメソッド
    @function_tool(
        description="発話内容が理解できない場合にのみ使用する。リトライ回数をチェックし、リトライメッセージを発話する"
    )
    async def check_and_increment_retry(self, ctx: RunContext, retry_key: str, retry_message: str):
        """リトライ回数をチェックして上限判定

        Args:
            retry_key: リトライの種類 (order_method, pickup_time, order_items, general)
            retry_message: ユーザーに発話するリトライメッセージ
        """
        try:
            # リトライ回数を増加
            retry_count = await self.userdata.increment_retry(retry_key)
            self.logger.info(f"リトライ回数を増加: {retry_key} = {retry_count}")

            # 上限判定
            if self.retry_service.should_terminate(retry_count):
                self.logger.warning(
                    f"リトライ上限に達しました: {retry_key} = {retry_count}/{self.retry_service.max_retries}"
                )

                # 終了メッセージを取得して発話
                termination_message = self.retry_service.get_termination_message()
                await self.session.say(termination_message)

                # リトライ上限に達したので終了理由を設定
                self.userdata.set_termination_reason(TerminationReason.RETRY_LIMIT_EXCEEDED)
            else:
                # 引数で渡されたリトライメッセージを発話
                await self.session.say(retry_message)

        except Exception as e:
            self.logger.error(f"リトライチェックでエラー: {e}", exc_info=True)

    @function_tool(description="通話を終了する。転送後、注文完了後、エラー時など、会話を終了する時に必ず呼び出す。")
    async def end_call(self, ctx: RunContext):
        """会話完了フラグを設定"""
        try:
            # RunContextのwait_for_playoutを使用して音声再生を待機
            await ctx.wait_for_playout()

            # 会話完了フラグを設定
            await self.userdata.set_conversation_completed(True)
            self.logger.info("会話を完了しました")

        except Exception as e:
            self.logger.error(f"会話終了処理でエラー: {e}", exc_info=True)
            # エラーでも会話は終了させる
            try:
                await self.userdata.set_conversation_completed(True)
            except Exception:
                pass
