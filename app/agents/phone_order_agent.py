"""電話注文受付エージェント（Phase 5: 商品注文処理完全実装）"""

import asyncio
import json
from datetime import datetime
from pathlib import Path

from livekit.agents import CloseEvent, RunContext, function_tool

from app.agents.base_agent import BaseRestaurantAgent
from app.core.models.common import AgentType, TerminationReason
from app.core.models.menu import OrderItem
from app.core.models.pickup_time import PickupTimeInterpretation
from app.core.services.order_service import OrderService
from app.core.services.pickup_time_context_builder import PickupTimeContextBuilder
from app.core.services.pickup_time_validator import PickupTimeValidator


class PhoneOrderAgent(BaseRestaurantAgent):
    """電話注文受付エージェント
    受取時間処理と商品注文処理の両方が利用可能。
    """

    def __init__(self, **kwargs):
        # BaseRestaurantAgentの初期化（Agentクラスの初期化は含まない）
        super().__init__(
            session_manager=kwargs["session_manager"],
            userdata=kwargs["userdata"],
            settings=kwargs["settings"],
        )

        # 受取時間処理のためのサービスを初期化
        # SessionManagerのキャッシュデータを使用
        self.pickup_time_validator = PickupTimeValidator(
            store_info=self.userdata.store_info,
            menus=self.session_manager.cached_menus,
            temporary_hours=self.session_manager.cached_temporary_hours,
        )
        self.pickup_time_context_builder = PickupTimeContextBuilder()

        # 商品注文処理のためのサービスを初期化
        # SessionManagerで初期化済みのMenuItemCacheRepositoryを使用
        self.order_service = OrderService(self.session_manager.menu_item_cache_repository)

        # 会話フローを一度だけ読み込んでキャッシュ
        self._flow_content = self._load_flow_markdown()

        # すべての属性が初期化された後にAgentクラスを初期化
        self._initialize_agent()

    async def on_enter(self) -> None:
        """エージェント開始時の処理 - 受取時間の質問を行う"""
        greeting = "ありがとうございます。ご希望の受取り日時をお伺いいたします"

        self.logger.info(f"PhoneOrderAgent greeting: {greeting}")

        # セッションタイマーを開始
        # RouterAgentからのハンドオフの場合、RouterAgentでcancel_all_timers()が呼ばれているので
        # 新しくタイマーを開始する必要がある
        await self.start_session_timers()

        # 受取時間の質問を発話
        await self.session.say(greeting, allow_interruptions=False)

        self.session.on("close", self.close)

    def _get_agent_type(self) -> AgentType:
        return AgentType.PHONE_ORDER

    def _load_flow_markdown(self) -> str:
        """会話フローのMarkdownファイルを読み込む"""
        flow_path = Path(__file__).parent.parent / "prompts" / "phone_order_agent_flow.md"
        try:
            with open(flow_path, encoding="utf-8") as f:
                content = f.read()
                self.logger.info("Successfully loaded flow markdown from file")
                return content
        except Exception as e:
            self.logger.warning(f"Failed to load flow markdown: {e}")
            # フォールバック: デフォルトのフローを返す
            return self._get_default_flow()

    def _get_default_flow(self) -> str:
        """Markdownファイルが読めない場合のデフォルトフロー"""
        return """## 会話フロー

（Markdownファイルが読み込めません。phone_order_agent_flow.mdを確認してください）"""

    def _get_initial_prompt(self) -> str:
        """電話注文エージェントの初期プロンプト（Phase 5: 商品注文処理完全実装）"""
        store_name = self.userdata.store_info.name

        # 受取時間コンテキストを生成
        pickup_context = self.pickup_time_context_builder.build_context(
            store_info=self.userdata.store_info,
            menus=self.session_manager.cached_menus,
            temporary_hours=self.session_manager.cached_temporary_hours,
        )

        return f"""あなたは{store_name}のテイクアウト注文受付スタッフです。
お客様からテイクアウト注文のご希望を確認済みです。これから注文の詳細を伺います。

{self._flow_content}

## 現在の日時と営業時間情報
{self._format_pickup_context(pickup_context)}

## 商品情報
{self._format_available_items()}
"""

    def _format_pickup_context(self, context: dict) -> str:
        """受取時間コンテキストをプロンプト用にフォーマット"""
        lines = [
            f"- 現在日時: {context['current_datetime']}",
            f"- 調理時間: {context['cooking_time']}分",
            f"- 最短受取可能時間: {context['earliest_pickup']}",
            (
                f"- 受取可能期間: {context['pickup_available_period']['start']} "
                f"から {context['pickup_available_period']['end']} まで"
            ),
            "",
            "営業時間（今後7日間）:",
        ]

        for day_info in context["store_hours"]:
            if day_info["is_closed"]:
                lines.append(f"- {day_info['date']} ({day_info['day_of_week']}): 休業")
            else:
                lines.append(f"- {day_info['date']} ({day_info['day_of_week']}): {day_info['hours']}")

        return "\n".join(lines)

    @function_tool(
        name="interpret_and_validate_pickup_time",
        description="ユーザーの発話から受取日時を解釈し、営業時間内で受取可能かを検証する。曖昧な表現や最短希望にも対応。",
    )
    async def interpret_and_validate_pickup_time(
        self,
        ctx: RunContext,
        user_utterance: str,
        date: str = "",
        time: str = "",
        needs_clarification: bool = False,
        interpretation_type: str = "absolute",
        clarification_message: str = "",
    ) -> dict:
        """ユーザーの発話から受取日時を解釈し、妥当性を検証

        Args:
            user_utterance: ユーザーの発話内容
            date: 解釈した日付（YYYY-MM-DD形式）。最短希望の場合は空文字
            time: 解釈した時刻（HH:MM形式）。最短希望の場合は空文字
            needs_clarification: 曖昧で確認が必要な場合True
            interpretation_type: "absolute"（通常）または"suggestion_request"（最短希望）
            clarification_message: 曖昧な場合の確認メッセージ

        Returns:
            解釈と検証結果の辞書
        """
        self.logger.info(
            f"interpret_and_validate_pickup_time called: utterance='{user_utterance}', "
            f"date={date}, time={time}, type={interpretation_type}"
        )

        # PickupTimeInterpretationオブジェクトを作成
        interpretation = PickupTimeInterpretation(
            date=date,
            time=time,
            needs_clarification=needs_clarification,
            interpretation_type=interpretation_type,  # type: ignore
            clarification_message=clarification_message if clarification_message else None,
        )

        # 曖昧で確認が必要な場合は、検証をスキップして解釈結果のみ返す
        if needs_clarification:
            return {
                "success": True,
                "needs_clarification": True,
                "clarification_message": clarification_message,
                "interpretation": {
                    "date": interpretation.date,
                    "time": interpretation.time,
                    "interpretation_type": interpretation.interpretation_type,
                },
            }

        # バリデーション実行
        result = self.pickup_time_validator.validate_from_interpretation(interpretation)

        if result.valid:
            return {
                "success": True,
                "valid": True,
                "needs_clarification": False,
                "datetime": result.data["datetime"],
                "display_date": result.data["display_date"],
                "display_time": result.data["display_time"],
                "interpretation": {
                    "date": interpretation.date,
                    "time": interpretation.time,
                    "interpretation_type": interpretation.interpretation_type,
                },
            }
        else:
            return {
                "success": True,
                "valid": False,
                "needs_clarification": False,
                "error_message": result.message,
                "error_kind": result.error_kind.value if result.error_kind else None,
                "interpretation": {
                    "date": interpretation.date,
                    "time": interpretation.time,
                    "interpretation_type": interpretation.interpretation_type,
                },
            }

    @function_tool(
        name="save_order_datetime",
        description="検証済みの受取日時を注文データとして保存する",
    )
    async def save_order_datetime(
        self,
        ctx: RunContext,
        datetime_iso: str,
        display_date: str,
        display_time: str,
    ) -> dict:
        """受取日時を保存

        Args:
            datetime_iso: ISO形式の日時文字列
            display_date: 表示用の日付（例：7月10日）
            display_time: 表示用の時刻（例：午後3時00分）

        Returns:
            保存結果
        """
        self.logger.info(f"save_order_datetime called: {datetime_iso}")

        # datetimeオブジェクトに変換
        pickup_datetime = datetime.fromisoformat(datetime_iso)

        # userdata に保存
        self.userdata.order_datetime = pickup_datetime
        self.userdata.order_datetime_display = f"{display_date} {display_time}"

        self.logger.info(f"Pickup datetime saved: {self.userdata.order_datetime_display}")

        return {
            "success": True,
            "message": f"受取日時を{display_date} {display_time}で承りました。",
        }

    # BaseRestaurantAgentのend_callメソッドをオーバーライド
    @function_tool(description="通話を終了する。転送後、注文完了後、エラー時など、会話を終了する時に必ず呼び出す。")
    async def end_call(self, ctx: RunContext, message: str):
        """会話完了フラグを設定

        Args:
            ctx: RunContext
            message: 終了メッセージ
        """
        if message:
            await self.session.say(message, allow_interruptions=False)

        # 注文があるかどうかで終了理由を変える
        if self.userdata.order_items:
            self.userdata.set_termination_reason(TerminationReason.ORDER_COMPLETED)
        else:
            self.userdata.set_termination_reason(TerminationReason.CONVERSATION_COMPLETED)

        # 親クラスのend_callを呼び出す
        await super().end_call(ctx)

    def _format_available_items(self) -> str:
        """利用可能な商品情報をフォーマット"""
        items_data = {"items": []}

        # MenuItemCacheRepositoryから全商品を取得
        menu_items = self.session_manager.menu_item_cache_repository.get_all_items()

        for item in menu_items:
            # 単品提供可能な商品のみ
            if item.can_serve_alone and item.order_method == "TAKE_OUT":
                item_info = {
                    "id": item.id,
                    "title": item.name,
                }

                # 品切れチェック
                if item.sales_state != "AVAILABLE":
                    item_info["is_sold_out"] = True

                # オプショングループ
                if item.option_groups:
                    item_info["option_groups"] = []
                    for group in item.option_groups:
                        group_info = {
                            "id": group.id,
                            "title": group.title,
                            "required": group.quantity.get("min", 0) > 0,
                            "max_same_option": group.quantity.get("max_same_option", 1),
                            "available_items": [opt_item.name for opt_item in group.items],
                        }
                        item_info["option_groups"].append(group_info)

                items_data["items"].append(item_info)

        return json.dumps(items_data, ensure_ascii=False, indent=2)

    @function_tool(
        raw_schema={
            "name": "parse_order_items",
            "description": "商品注文を解析して検証する - ユーザーが商品名や数量を伝えた時に使用",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_items": {
                        "type": "array",
                        "description": "注文商品のリスト",
                        "items": {
                            "type": "object",
                            "properties": {
                                "item_name": {"type": "string", "description": "商品名（正確な商品名を使用）"},
                                "quantity": {"type": "integer", "description": "数量", "minimum": 1, "default": 1},
                                "options": {
                                    "type": "array",
                                    "description": "オプションのリスト",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "option_name": {
                                                "type": "string",
                                                "description": "オプション名（正確な名前）",
                                            },
                                            "quantity": {
                                                "type": "integer",
                                                "description": "オプション数量",
                                                "minimum": 1,
                                                "default": 1,
                                            },
                                        },
                                        "required": ["option_name"],
                                        "additionalProperties": False,
                                    },
                                    "default": [],
                                },
                            },
                            "required": ["item_name"],
                            "additionalProperties": False,
                        },
                    }
                },
                "required": ["order_items"],
            },
        },
    )
    async def parse_order_items(self, ctx: RunContext, raw_arguments: dict[str, object]) -> dict:
        """注文商品を解析して検証

        Args:
            raw_arguments: OpenAIから渡される生の引数辞書

        Returns:
            検証結果の辞書
        """
        order_items = raw_arguments.get("order_items", [])
        if not isinstance(order_items, list):
            order_items = []

        if not order_items:
            return {
                "success": False,
                "message": (
                    "申し訳ございません。商品を聞き取ることができませんでした。もう一度お願いできますでしょうか。"
                ),
                "items": [],
                "total_amount": 0,
                "errors": ["注文商品が指定されていません"],
            }

        self.logger.info(f"parse_order_items called with {len(order_items)} items")

        # ユーザーから発話された注文商品をパース
        result = self.order_service.parse_user_order_items(order_items)

        if result.success:
            # 成功時は商品情報を返す
            items_data = []
            for item in result.items:
                item_dict = {
                    "item_id": item.item_id,
                    "item_name": item.item_name,
                    "quantity": item.quantity,
                    "unit_price": item.unit_price,
                    "total_price": item.total_price,
                    "options": item.options,  # すでに辞書のリストなのでそのまま使用
                }
                items_data.append(item_dict)

            return {
                "success": True,
                "items": items_data,
                "total_amount": result.total_amount,
                "message": result.message,
            }
        else:
            # エラー時
            return {
                "success": False,
                "items": [],
                "total_amount": 0,
                "message": result.message,
                "errors": result.errors,
            }

    @function_tool(
        name="save_order_items",
        description="検証済みの注文商品を保存する（items_jsonは必ず標準的なJSON形式でダブルクォートを使用）",
    )
    async def save_order_items(self, ctx: RunContext, items_json: str, total_amount: int) -> dict:
        """注文商品を保存

        Args:
            items_json: 検証済み商品情報のJSON文字列（必ずダブルクォートを使用した標準的なJSON形式）
            total_amount: 合計金額

        Returns:
            保存結果
        """
        self.logger.info(f"save_order_items called with total_amount={total_amount}")

        try:
            # JSONをパース
            items_data = json.loads(items_json)

            # OrderItemのリストに変換
            order_items = []
            for item in items_data:
                # オプションのタプルリストを作成
                options = [
                    (
                        opt["option_id"],
                        opt["option_name"],
                        opt["option_price"],
                        opt["quantity"],
                    )
                    for opt in item.get("options", [])
                ]

                order_item = OrderItem(
                    item_id=item["item_id"],
                    item_name=item["item_name"],
                    item_kana_name="",  # Phase 5では仮の値
                    quantity=item["quantity"],
                    unit_price=item["unit_price"],
                    options=options,
                )
                order_items.append(order_item)

            # userdataに保存
            self.userdata.order_items = order_items
            self.userdata.total_amount = total_amount

            # 商品数を数える（オプションは含まない）
            total_quantity = sum(item.quantity for item in order_items)

            self.logger.info(f"Saved {len(order_items)} items with total quantity {total_quantity}")

            return {
                "success": True,
                "message": f"{total_quantity}品の商品を保存しました。合計金額は{total_amount:,}円です。",
            }

        except json.JSONDecodeError as e:
            self.logger.error(f"JSON decode error: {e}")
            return {
                "success": False,
                "message": "注文商品の形式が不正です。",
            }
        except Exception as e:
            self.logger.error(f"Unexpected error in save_order_items: {e}")
            return {
                "success": False,
                "message": "注文商品の保存に失敗しました。",
            }

    @function_tool(
        name="confirm_customer_name",
        description="ユーザーが伝えた名前を解釈して確認用に整形する",
    )
    async def confirm_customer_name(
        self,
        ctx: RunContext,
        customer_utterance: str,
        interpreted_name_kana: str,
    ) -> dict:
        """注文者の名前を解釈

        Args:
            customer_utterance: ユーザーの発話内容（例：「やまだたろうです」）
            interpreted_name_kana: 解釈した名前のカタカナ表記（例：「ヤマダタロウ」）

        Returns:
            解釈結果の辞書
        """
        self.logger.info("confirm_customer_name called")

        # 名前の基本的なバリデーション
        if not interpreted_name_kana or len(interpreted_name_kana.strip()) == 0:
            return {
                "success": False,
                "message": "お名前を聞き取ることができませんでした。もう一度お願いできますでしょうか。",
            }

        # 一時的に保存（確認待ち状態）
        self.userdata.customer_name = interpreted_name_kana.strip()

        return {
            "success": True,
            "name": interpreted_name_kana.strip(),
            "message": f"{interpreted_name_kana.strip()}様でよろしいですか？",
        }

    @function_tool(
        name="save_customer_name",
        description="確認済みの名前を保存する",
    )
    async def save_customer_name(self, ctx: RunContext) -> dict:
        """注文者の名前を保存

        Returns:
            保存結果の辞書
        """
        self.logger.info("save_customer_name called")

        # 名前が設定されているか確認
        if not self.userdata.customer_name:
            return {
                "success": False,
                "message": "お名前が設定されていません。",
            }

        # 確認済みフラグを設定
        self.userdata.customer_name_confirmed = True

        return {
            "success": True,
        }

    @function_tool(
        name="confirm_order",
        description="注文内容を確定し、最終処理を行う",
    )
    async def confirm_order(self, ctx: RunContext) -> dict:
        """注文を確定する

        Returns:
            確定結果
        """
        self.logger.info("confirm_order called")

        self.session.say("最終確認をしております。しばらくお待ち下さい。", allow_interruptions=False)

        # 受取日時の確認
        if not self.userdata.order_datetime:
            return {
                "success": False,
                "message": "受取日時が設定されていません。",
            }

        # 注文商品の確認
        if not self.userdata.order_items:
            return {
                "success": False,
                "message": "注文商品が設定されていません。",
            }

        # 注文者名前の確認
        if not self.userdata.customer_name_confirmed:
            return {
                "success": False,
                "message": "お名前の確認が完了していません。",
            }

        # ここで実際のシステムでは注文をバックエンドに送信する処理を行う
        # Phase 5ではモックとして成功を返す

        # 注文確定フラグを設定（暫定）
        self.userdata.order_confirmed = True

        self.logger.info(
            f"Order confirmed: {len(self.userdata.order_items)} items, "
            f"total: {self.userdata.total_amount}, "
            f"pickup: {self.userdata.order_datetime_display}"
        )

        return {
            "success": True,
            "message": "注文を確定しました",
        }

    @function_tool(
        name="transfer_to_store",
        description="店舗への電話転送を実行する。お客様が転送を希望した場合に使用。",
    )
    async def transfer_to_store(self, ctx: RunContext) -> None:
        """店舗への電話転送を実行"""
        # SessionManagerから転送ツールを取得
        if not self.session_manager.transfer_tools:
            self.logger.error("Transfer tools not initialized in SessionManager")
            self.userdata.set_termination_reason(TerminationReason.AGENT_ERROR)
            return

        # sessionを渡して転送を実行
        await self.session_manager.transfer_tools.transfer_to_store(self, session=self.session)

    def close(self, ev: CloseEvent):
        """セッション終了時の処理"""
        self.logger.info(f"PhoneOrderAgent close called: reason={ev.reason}")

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
