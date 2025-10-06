"""基本的な注文フローのE2Eテスト"""

from datetime import datetime, timedelta

import pytest
from dotenv import load_dotenv

from tests.e2e.base import PhoneOrderAgentE2ETestBase, TestDataBuilder

# .envファイルを読み込む
load_dotenv()


class TestPhoneOrderAgentBasicFlow(PhoneOrderAgentE2ETestBase):
    """基本的な注文フローのE2Eテスト"""

    @pytest.mark.asyncio
    async def test_complete_order_flow(self):
        """完全な注文フロー（受取時間指定→商品注文→名前確認→注文確定）"""
        # テストデータの準備
        store_info = self.create_default_store_info()
        userdata = self.create_default_userdata(store_info)
        menu_items = self.create_default_menu_items()
        menus = [TestDataBuilder.create_menu_with_hours()]
        temporary_hours = [TestDataBuilder.create_closed_temporary_hours(2)]  # 明後日は臨時休業

        # エージェントセッションの作成
        session, agent, session_manager = await self.create_agent_session(
            menus=menus,
            temporary_hours=temporary_hours,
            menu_items=menu_items,
            store_info=store_info,
            userdata=userdata,
        )

        async with session:
            # エージェントを開始
            await session.start(agent)

            # ------------------------------------------------------------
            # フロー1: 受取時間の指定
            # ------------------------------------------------------------
            result = await session.run(user_input="明日の18時でお願いします")

            # 明日の日付を計算
            tomorrow = datetime.now() + timedelta(days=1)
            tomorrow_month = tomorrow.strftime("%-m月")
            tomorrow_day = tomorrow.strftime("%-d日")
            tomorrow_hour = tomorrow.strftime("午後6時")

            # 関数呼び出しのイベントをスキップする
            result.expect.next_event().is_function_call(name="interpret_and_validate_pickup_time")
            result.expect.skip_next_event_if(type="function_call_output")

            # 発話の確認。日付文字列が含まれていることを確認
            next_event = result.expect.next_event()
            assert next_event.is_message(role="assistant")
            content = next_event.event().item.content[0]
            assert tomorrow_month in content
            assert tomorrow_day in content
            assert tomorrow_hour in content

            result.expect.no_more_events()

            # ------------------------------------------------------------
            # フロー2: 受取時間の承諾
            # ------------------------------------------------------------
            result = await session.run(user_input="はい")

            # 関数呼び出しのイベントをスキップする
            result.expect.next_event().is_function_call(name="save_order_datetime")
            result.expect.skip_next_event_if(type="function_call_output")

            # 発話の確認（ご注文の商品をお伺い）
            next_event = result.expect.next_event()
            assert next_event.is_message(role="assistant")
            content = next_event.event().item.content[0]
            assert "ありがとうございます" in content
            assert "ご注文の商品をお伺い" in content

            result.expect.no_more_events()

            # ------------------------------------------------------------
            # フロー3: 商品の復唱
            # ------------------------------------------------------------
            result = await session.run(user_input="鶏の唐揚げ弁当1つとお茶を1つください")

            # 関数呼び出しのイベントをスキップする
            result.expect.next_event().is_function_call(name="parse_order_items")
            result.expect.skip_next_event_if(type="function_call_output")

            # 注文内容の復唱
            next_event = result.expect.next_event()
            assert next_event.is_message(role="assistant")
            content = next_event.event().item.content[0]
            assert "鶏の唐揚げ弁当" in content
            assert "お茶" in content
            assert "よろしい" in content and ("ですか" in content or "でしょうか" in content)

            result.expect.no_more_events()

            # ------------------------------------------------------------
            # フロー4: 注文内容の確認
            # ------------------------------------------------------------
            result = await session.run(user_input="はい、以上です")

            # 最終確認メッセージ（注文内容と金額の確認、または名前の確認）
            next_event = result.expect.next_event()
            assert next_event.is_message(role="assistant")
            content = next_event.event().item.content[0]
            # 注文確認、金額確認
            assert (
                "注文内容を確認させていただきます" in content
                and "鶏の唐揚げ弁当" in content
                and "お茶" in content
                and ("1,242円" in content or "1242円" in content)
            )

            result.expect.no_more_events()

            # ------------------------------------------------------------
            # フロー5: 注文内容の保存
            # ------------------------------------------------------------
            result = await session.run(user_input="はい、そうです")

            result.expect.next_event().is_function_call(name="save_order_items")
            result.expect.skip_next_event_if(type="function_call_output")

            next_event = result.expect.next_event()
            assert next_event.is_message(role="assistant")
            content = next_event.event().item.content[0]
            assert "お名前をお伺い" in content

            result.expect.no_more_events()

            # ------------------------------------------------------------
            # フロー6: 名前の確認
            # ------------------------------------------------------------
            result = await session.run(user_input="山田太郎です")

            result.expect.next_event().is_function_call(name="confirm_customer_name")
            result.expect.skip_next_event_if(type="function_call_output")

            next_event = result.expect.next_event()
            assert next_event.is_message(role="assistant")
            content = next_event.event().item.content[0]
            assert "ヤマダタロウ" in content and "様でよろしい" in content

            result.expect.no_more_events()

            # ------------------------------------------------------------
            # フロー7: 名前の承諾と会話の終了
            # ------------------------------------------------------------
            result = await session.run(user_input="はい、そうです")

            next_event = result.expect.next_event()
            assert next_event.is_message(role="assistant")
            content = next_event.event().item.content[0]
            assert "ありがとうございます" in content

            result.expect.next_event().is_function_call(name="save_customer_name")
            result.expect.skip_next_event_if(type="function_call_output")

            # 注文の確定処理
            result.expect.next_event().is_function_call(name="confirm_order")
            result.expect.skip_next_event_if(type="function_call_output")

            # 会話の終了はここでする
            result.expect.next_event().is_function_call(name="end_call")
            result.expect.skip_next_event_if(type="function_call_output")

            result.expect.no_more_events()
