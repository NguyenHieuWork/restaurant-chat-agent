"""初期振り分けエージェント"""

import asyncio

from livekit.agents import CloseEvent, RunContext, function_tool

# FunctionCallResultはv1.1.1には存在しないため、代わりに辞書を使用
from app.agents.base_agent import BaseRestaurantAgent
from app.agents.phone_order_agent import PhoneOrderAgent
from app.core.models.common import AgentType, TerminationReason


class RouterAgent(BaseRestaurantAgent):
    """初期振り分けエージェント

    将来的にはユーザーの要望に応じて適切なエージェントに振り分ける役割。
    Phase 1では電話注文エージェントへのハンドオフのみを実装。
    """

    def __init__(self, **kwargs):
        # BaseRestaurantAgentの初期化（Agentクラスの初期化は含まない）
        super().__init__(
            session_manager=kwargs["session_manager"],
            userdata=kwargs["userdata"],
            settings=kwargs["settings"],
        )

        # すべての属性が初期化された後にAgentクラスを初期化
        self._initialize_agent()

    async def on_enter(self) -> None:
        """エージェント開始時の処理 - 初期挨拶を行う"""
        store_name = self.userdata.store_info.name

        greeting = (
            f"お電話ありがとうございます！{store_name}の電話注文受付AIアシスタントです。"
            "この通話内容は、サービスの品質向上と、より正確な情報提供のため利用させていただきます。"
            f"ご了承ください。お客様のご用件は、{store_name}へのテイクアウト注文でよろしいでしょうか？"
        )

        self.logger.info(f"RouterAgent greeting: {greeting}")

        # セッションタイマーとイベントハンドラーを先に開始
        await self.start_session_timers()

        # 挨拶を発話（割り込み不可）
        await self.session.say(greeting, allow_interruptions=False)

        self.session.on("close", self.close)

    def _get_agent_type(self) -> AgentType:
        return AgentType.ROUTER

    def _get_initial_prompt(self) -> str:
        """ルーターエージェントの初期プロンプト"""
        store_name = self.userdata.store_info.name

        return f"""あなたは{store_name}の電話注文受付AIアシスタントです。
お客様からの電話を受けて、適切な対応をします。

初期挨拶はすでに完了しています。お客様の応答を待って、適切に対応してください。

## 対応方法
- お客様が「はい」「お願いします」など肯定的な応答をした場合：
  - 即座にroute_to_phone_order_agent関数を呼び出して、電話注文受付エージェントに引き継いでください
  - 引き継ぐ際には何も言わずに、そのまま関数を呼び出してください
  
- お客様が「いいえ」「違います」など否定的な応答をした場合：
    - 転送機能が有効な場合、次の発話をしてお客様の返答を待ちます。
      - 発話内容：「申し訳ございません。こちらはテイクアウト専用のお電話となっております。
        店舗へ直接お繋ぎすることも可能ですが、いかがいたしましょうか？」
    - ユーザーが肯定する場合 transfer_to_store を呼び出して転送
    - ユーザーが否定する場合、呼び出す際は何も言わずに end_call を呼び出し会話終了
      - message：「かしこまりました。お役に立てず申し訳ございません。それではお電話をお切りします。
      ありがとうございました。」

## リトライ管理
お客様の発話内容が理解できない場合のみ、check_and_increment_retry を使用してください。  
リトライ管理なしで「もう一度お願いします」と言わない。

retry_key は以下を使用：
- retry_key は "general" を使用

## 通話終了
- 次のいずれかの場合に通話を終了する。end_call を呼び出す。
  - お客様が明確に電話を切りたいと意思表示した場合（「じゃあいいです」「切ります」など）
  - お客様が「ありがとうございました」などの終了の挨拶をした場合
  - 店舗への転送が完了した場合（transfer_to_storeが成功した場合）

## 重要な注意事項
- 挨拶は必ず上記の通りに行ってください（一字一句変えずに）
- テイクアウト注文を希望された場合は、必ずroute_to_phone_order_agent関数を使用してください
- 引き継ぎ時に「お繋ぎします」などの余計な発言はしないでください
"""

    @function_tool(name="route_to_phone_order_agent")
    async def route_to_order_agent(self, ctx: RunContext) -> PhoneOrderAgent:
        """電話注文受付エージェントにハンドオフする

        テイクアウト注文を希望されたお客様を、専門の注文受付エージェントに引き継ぎます。
        """
        # エージェントタイプを更新
        self.userdata.update_agent(AgentType.PHONE_ORDER)

        # PhoneOrderAgentのインスタンスを作成して返す
        return PhoneOrderAgent(
            session_manager=self.session_manager,
            userdata=self.userdata,
            settings=self.settings,
        )

    # BaseRestaurantAgentのend_callメソッドをオーバーライド
    @function_tool(description="通話を終了する。転送後、注文完了後、エラー時など、会話を終了する時に必ず呼び出す。")
    async def end_call(self, ctx: RunContext, message: str):
        """会話完了フラグを設定

        Args:
            message: 終了メッセージ
        """
        if message:
            await self.session.say(message, allow_interruptions=False)

        # RouterAgentでの終了は基本的に会話完了
        self.userdata.set_termination_reason(TerminationReason.CONVERSATION_COMPLETED)

        # 親クラスのend_callを呼び出す
        await super().end_call(ctx)

    def close(self, ev: CloseEvent):
        """セッション終了時の処理"""
        self.logger.info(f"RouterAgent close called: reason={ev.reason}")

        # 既に終了理由が設定されていない場合のみ設定
        if not self.userdata.termination_reason:
            # CloseReasonに基づいて適切なTerminationReasonを設定
            reason_mapping = {
                "PARTICIPANT_DISCONNECTED": TerminationReason.USER_HANGUP,
                "ERROR": TerminationReason.AGENT_ERROR,
                "JOB_SHUTDOWN": TerminationReason.AGENT_ERROR,
            }

            close_reason_str = str(ev.reason).split(".")[-1]  # CloseReason.ERROR -> ERROR
            termination_reason = reason_mapping.get(close_reason_str)

            if termination_reason:
                self.userdata.set_termination_reason(termination_reason)

        # 会話履歴を保存

        asyncio.create_task(self.session_manager.terminate())

    @function_tool(
        description=("店舗への電話転送を実行する。テイクアウト以外の要望（予約、営業時間の確認など）の場合に使用。")
    )
    async def transfer_to_store(self, ctx: RunContext) -> None:
        """店舗への電話転送を実行"""
        self.logger.info("RouterAgent: 店舗への電話転送を開始")

        # SessionManagerから転送ツールを取得
        if not self.session_manager.transfer_tools:
            self.logger.error("Transfer tools not initialized in SessionManager")
            self.userdata.set_termination_reason(TerminationReason.AGENT_ERROR)
            return

        # sessionを渡して転送を実行
        await self.session_manager.transfer_tools.transfer_to_store(self, session=self.session)
