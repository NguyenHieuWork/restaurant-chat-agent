"""E2Eテストの共通基底クラス"""

from abc import ABC
from datetime import datetime, timedelta

from google.genai import types  # type: ignore[import-unresolved]
from livekit.agents import AgentSession
from livekit.agents.cli.log import setup_logging
from livekit.plugins import google

from app.agents.phone_order_agent import PhoneOrderAgent
from app.core.config import Settings, get_settings
from app.core.infrastructure.repositories.menu_item_cache_repository import MenuItemCacheRepository
from app.core.models.common import AgentType
from app.core.models.enums import DayOfWeek
from app.core.models.menu import MenuItem
from app.core.models.session import SessionUserData
from app.core.models.store import Menu, Period, StoreInfo, TemporaryHours


class MockSessionManager:
    """テスト用のSessionManager"""

    def __init__(
        self,
        userdata: SessionUserData,
        menus: list[Menu],
        temporary_hours: list[TemporaryHours],
        menu_items: list[MenuItem],
    ):
        self.userdata = userdata
        self.cached_menus = menus
        self.cached_temporary_hours = temporary_hours
        self.menu_item_cache_repository = MenuItemCacheRepository(menu_items=menu_items)
        self.transfer_tools = None
        self.conversation_history: list[dict] = []  # テスト検証用

    async def on_conversation_update(self, speaker: str, message: str):
        """会話履歴の更新（テスト検証用に保存）"""
        self.conversation_history.append({"speaker": speaker, "message": message, "timestamp": datetime.now()})

    async def terminate(self):
        """終了処理"""
        pass


class TestDataBuilder:
    """テストデータの構築を支援するビルダークラス"""

    @staticmethod
    def create_menu_with_hours(
        lunch_start: str = "11:00", lunch_end: str = "14:00", dinner_start: str = "17:00", dinner_end: str = "22:00"
    ) -> Menu:
        """営業時間を指定してメニューを作成"""
        lunch_period = Period(start_time=lunch_start, end_time=lunch_end)
        dinner_period = Period(start_time=dinner_start, end_time=dinner_end)

        day_of_week_periods = {
            DayOfWeek.MONDAY: [lunch_period, dinner_period],
            DayOfWeek.TUESDAY: [lunch_period, dinner_period],
            DayOfWeek.WEDNESDAY: [lunch_period, dinner_period],
            DayOfWeek.THURSDAY: [lunch_period, dinner_period],
            DayOfWeek.FRIDAY: [lunch_period, dinner_period],
            DayOfWeek.SATURDAY: [lunch_period, dinner_period],
            DayOfWeek.SUNDAY: [lunch_period, dinner_period],
        }

        return Menu(
            id="menu-001",
            name="基本メニュー",
            day_of_week_periods=day_of_week_periods,
        )

    @staticmethod
    def create_menu_item(
        id: str,
        name: str,
        price: int,
        tax_rate: int = 8,
        kana_name: str | None = None,
        description: str | None = None,
        can_serve_alone: bool = True,
        order_method: str = "TAKE_OUT",
        sales_state: str = "AVAILABLE",
        **kwargs,
    ) -> MenuItem:
        """メニューアイテムを作成"""
        return MenuItem(
            id=id,
            delivery_store_id="store-001",
            takeout_price=price,
            takeout_tax_rate=tax_rate,
            name=name,
            kana_name=kana_name or name,
            description=description or f"{name}の説明",
            can_serve_alone=can_serve_alone,
            order_method=order_method,
            sales_state=sales_state,
            **kwargs,
        )

    @staticmethod
    def create_closed_temporary_hours(days_from_today: int) -> TemporaryHours:
        """指定日数後の臨時休業を作成"""
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        target_day = today + timedelta(days=days_from_today)

        return TemporaryHours(
            id=f"temp-{days_from_today}",
            start_time=target_day.isoformat(),
            end_time=(target_day + timedelta(days=1)).isoformat(),
            is_closed=True,
        )


class PhoneOrderAgentE2ETestBase(ABC):
    """E2Eテストの共通基底クラス"""

    @staticmethod
    async def create_agent_session(
        menus: list[Menu],
        temporary_hours: list[TemporaryHours],
        menu_items: list[MenuItem],
        store_info: StoreInfo,
        userdata: SessionUserData,
        settings: Settings | None = None,
    ) -> tuple[AgentSession, PhoneOrderAgent, MockSessionManager]:
        """AgentSessionとPhoneOrderAgentを作成する共通メソッド"""
        if settings is None:
            settings = get_settings()

        # LLMの初期化
        llm = google.LLM(
            model=settings.google_llm_model_phone_order_agent,
            temperature=0.3,
            vertexai=True,
            location="global",
            http_options=types.HttpOptions(
                timeout=5000  # 5秒
            ),
        )

        # AgentSessionの作成
        session = AgentSession(llm=llm)

        # MockSessionManagerの作成
        session_manager = MockSessionManager(
            userdata=userdata,
            menus=menus,
            temporary_hours=temporary_hours,
            menu_items=menu_items,
        )

        # PhoneOrderAgentの作成
        agent = PhoneOrderAgent(
            session_manager=session_manager,
            userdata=userdata,
            settings=settings,
        )

        # タイマーのモック化
        async def mock_start_session_timers():
            pass

        setup_logging(log_level="DEBUG", devmode=True, console=True)

        agent.start_session_timers = mock_start_session_timers  # type: ignore[assignment]

        return session, agent, session_manager

    @staticmethod
    def create_default_store_info() -> StoreInfo:
        """デフォルトの店舗情報を作成"""
        return StoreInfo(
            delivery_store_id="store-001",
            name="テスト飲食店",
            cooking_time_minutes=15,
            system_time_minutes=10,
            takeout_start_days_offset=0,
            takeout_end_days_offset=7,
        )

    @staticmethod
    def create_default_userdata(store_info: StoreInfo) -> SessionUserData:
        """デフォルトのユーザーデータを作成"""
        return SessionUserData(
            session_id="test-session-001",
            participant_identity="test-participant",
            phone_number="03-1234-5678",
            current_agent=AgentType.PHONE_ORDER,
            store_info=store_info,
        )

    @staticmethod
    def create_default_menu_items() -> list[MenuItem]:
        """デフォルトのメニューアイテムを作成"""
        builder = TestDataBuilder()
        return [
            builder.create_menu_item(
                id="item-001",
                name="鶏の唐揚げ弁当",
                kana_name="トリノカラアゲベントウ",
                price=1000,
                description="ジューシーな鶏の唐揚げが入った人気の弁当",
            ),
            builder.create_menu_item(
                id="item-002",
                name="焼肉弁当",
                kana_name="ヤキニクベントウ",
                price=1200,
                description="特製タレで焼いた焼肉弁当",
            ),
            builder.create_menu_item(
                id="item-003",
                name="お茶",
                kana_name="オチャ",
                price=150,
                description="さっぱりとしたお茶",
            ),
        ]
