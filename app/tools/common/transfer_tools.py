"""店舗への電話転送ツール"""

import asyncio
import logging
from typing import TYPE_CHECKING, Any

from app.core.models.common import TerminationReason
from app.core.services.transfer_service import TransferService

if TYPE_CHECKING:
    from livekit.agents import JobContext

    from app.core.config import Settings
    from app.core.models.session import SessionUserData
    from app.core.models.store import StoreInfo


logger = logging.getLogger(__name__)


class TransferTools:
    """全エージェント共通の転送ツール"""

    def __init__(
        self,
        job_ctx: "JobContext",
        transfer_service: TransferService,
        settings: "Settings",
        store_info: "StoreInfo",
        menus: list[Any] | None = None,
        temporary_hours: list[Any] | None = None,
    ):
        self.job_ctx = job_ctx
        self.transfer_service = transfer_service
        self.settings = settings
        self.store_info = store_info
        self.menus = menus
        self.temporary_hours = temporary_hours

    async def transfer_to_store(self, ctx: Any, session: Any) -> None:
        """店舗への電話転送を実行する

        Args:
            ctx: エージェントコンテキスト（userdataの取得用）
            session: LiveKitのsession（発話用）
        """
        # ctxはAgentインスタンスなので、userdataを直接参照
        userdata: SessionUserData = ctx.userdata

        # 転送可否判定（ビジネスロジック）
        can_transfer, reason = self.transfer_service.can_transfer_now(self.menus, self.temporary_hours)
        if not can_transfer:
            logger.warning(f"Transfer not allowed: {reason}")
            # エラーメッセージを生成
            error_message = self.transfer_service.format_transfer_failure_message(reason)
            await session.say(error_message, allow_interruptions=False)
            # 転送が失敗したため、エラーとして終了
            userdata.set_termination_reason(TerminationReason.AGENT_ERROR)
            return

        # 転送先電話番号を取得
        transfer_destination = self.transfer_service.get_transfer_destination()

        # 転送前のメッセージを発話
        transfer_message = "それではお繋ぎいたしますので少々お待ちください。"
        logger.info("転送前メッセージを発話します")
        await session.say(transfer_message, allow_interruptions=False)

        # SIP参加者のidentityを取得
        participant_identity = userdata.participant_identity
        if not participant_identity:
            logger.error("Participant identity not found in userdata")
            error_message = (
                "申し訳ございません。技術的な問題により、"
                "お繋ぎすることができません。恐れ入りますが、直接店舗にお電話ください。"
            )
            await session.say(error_message, allow_interruptions=False)
            # 技術的な問題のため、エラーとして終了
            userdata.set_termination_reason(TerminationReason.AGENT_ERROR)
            return

        # 転送を実行（LiveKit操作）
        logger.info(f"Transferring call to {transfer_destination}")
        transfer_success = await self._transfer_sip_participant(
            participant_identity=participant_identity, phone_number=transfer_destination, userdata=userdata
        )

        if not transfer_success:
            logger.error("Transfer failed")
            # 転送失敗時のエラーメッセージを発話（既存実装と同じ文言）
            error_message = (
                "申し訳ございません。転送中にエラーが発生しました。"
                "恐れ入りますが、直接店舗にお電話いただけますでしょうか。"
            )
            logger.info("転送エラーメッセージを発話します")
            await session.say(error_message, allow_interruptions=False)

            # 転送APIが失敗したため、エラーとして終了
            userdata.set_termination_reason(TerminationReason.AGENT_ERROR)
            return

    async def _transfer_sip_participant(
        self, participant_identity: str, phone_number: str, userdata: "SessionUserData"
    ) -> bool:
        """SIP参加者を転送

        Args:
            participant_identity: SIP参加者の識別子
            phone_number: 転送先電話番号（tel:プレフィックス付き）
            userdata: セッションのユーザーデータ

        Returns:
            転送成功の可否
        """
        try:
            # participant_identityの存在確認
            if not participant_identity:
                logger.error("No participant identity provided")
                return False

            # 転送APIが利用可能かチェック
            if not hasattr(self.job_ctx, "transfer_sip_participant"):
                logger.error("transfer_sip_participant API not available")
                return False

            # 転送を実行
            logger.info(f"Transferring SIP participant {participant_identity} to {phone_number}")

            # 転送結果を格納する変数
            transfer_result = {"success": False, "error": None}

            # 転送完了を待つためのイベント
            transfer_complete = asyncio.Event()

            # ダイヤルトーンを再生しながら転送（既存実装と同じ方法）
            def on_sip_transfer_done(f: asyncio.Future):
                """転送完了時のコールバック"""
                if f.exception():
                    userdata.set_termination_reason(TerminationReason.AGENT_ERROR)
                    logger.error(f"Error transferring SIP participant: {f.exception()}")
                    transfer_result["success"] = False
                    transfer_result["error"] = f.exception()
                else:
                    userdata.set_termination_reason(TerminationReason.TRANSFER_COMPLETED)
                    logger.info(f"Successfully transferred to {phone_number}")
                    transfer_result["success"] = True

                # 完了を通知
                transfer_complete.set()

            # 転送を開始
            transfer_future = self.job_ctx.transfer_sip_participant(
                participant=participant_identity,
                transfer_to=phone_number,
                play_dialtone=True,
            )
            transfer_future.add_done_callback(on_sip_transfer_done)

            # 転送完了を待つ（最大30秒）
            try:
                await asyncio.wait_for(transfer_complete.wait(), timeout=30.0)
            except asyncio.TimeoutError:
                logger.error("Transfer operation timed out after 30 seconds")
                return False

            return transfer_result["success"]

        except Exception as e:
            logger.error(f"Failed to transfer SIP participant: {e}", exc_info=True)
            return False
