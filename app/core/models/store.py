"""店舗関連のデータモデル"""

from dataclasses import dataclass, field

from app.core.models.enums import DayOfWeek


@dataclass
class Period:
    """営業時間帯"""

    start_time: str  # HH:MM形式
    end_time: str  # HH:MM形式


@dataclass
class StoreInfo:
    """店舗情報を表すデータクラス"""

    name: str
    delivery_store_id: str = ""
    phone_number: str = ""
    cooking_time_minutes: int = 15
    system_time_minutes: int = 10
    takeout_start_days_offset: int = 0
    takeout_end_days_offset: int = 7
    # 将来的に必要な属性
    # business_hours: list[dict[str, Any]] = field(default_factory=list)

    def get_total_preparation_minutes(self) -> int:
        """合計準備時間（調理時間＋システム時間）を取得"""
        return self.cooking_time_minutes + self.system_time_minutes


@dataclass
class Menu:
    """メニュー情報を表すデータクラス（Phase 4で拡張）"""

    id: str
    name: str
    day_of_week_periods: dict[DayOfWeek, list[Period]] = field(default_factory=dict)


@dataclass
class TemporaryHours:
    """臨時営業時間を表すデータクラス（Phase 4ではISO形式）"""

    id: str
    start_time: str  # ISO形式 (例: 2024-01-22T00:00:00)
    end_time: str  # ISO形式 (例: 2024-01-22T23:59:59)
    is_closed: bool = False


@dataclass
class AiCallStore:
    """DynamoDB ai_call_stores table model."""

    # Primary Key
    auth_store_id: int  # 拠点店舗ID (Primary Key)

    # GSI Key
    called_phone_number: str  # 着信番号 (GSI Primary Key)

    # Store attributes
    forwarding_phone_number: str  # 転送電話番号
    cooking_time: int  # 調理時間
    takeout_start_days_offset: int  # テイクアウト開始日オフセット
    takeout_end_days_offset: int  # テイクアウト終了日オフセット

    # Store info
    store_name: str  # 店舗名
    store_name_kana: str  # 店舗名カナ
    store_state: str  # 店舗状態

    # Metadata
    created_at: str  # 作成時刻

    @classmethod
    def from_dynamo_item(cls, item: dict) -> "AiCallStore":
        """Create AiCallStore from DynamoDB item."""
        return cls(
            auth_store_id=int(item["auth_store_id"]),
            called_phone_number=item["called_phone_number"],
            forwarding_phone_number=item["forwarding_phone_number"],
            cooking_time=int(item["cooking_time"]),
            takeout_start_days_offset=int(item["takeout_start_days_offset"]),
            takeout_end_days_offset=int(item["takeout_end_days_offset"]),
            store_name=item["store_name"],
            store_name_kana=item["store_name_kana"],
            store_state=item["store_state"],
            created_at=item["created_at"],
        )

    def to_dynamo_item(self) -> dict:
        """Convert to DynamoDB item format."""
        return {
            "auth_store_id": self.auth_store_id,
            "called_phone_number": self.called_phone_number,
            "forwarding_phone_number": self.forwarding_phone_number,
            "cooking_time": self.cooking_time,
            "takeout_start_days_offset": self.takeout_start_days_offset,
            "takeout_end_days_offset": self.takeout_end_days_offset,
            "store_name": self.store_name,
            "store_name_kana": self.store_name_kana,
            "store_state": self.store_state,
            "created_at": self.created_at,
        }

    def __str__(self) -> str:
        return f"AiCallStore(id={self.auth_store_id}, phone={self.called_phone_number})"
