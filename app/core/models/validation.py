"""バリデーション関連のデータモデル"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class PickupTimeErrorKind(Enum):
    """受取時間エラーの種類"""

    ERR_INVALID_DATETIME = "invalid_datetime"
    ERR_TARGET_DATE_BEFORE_CURRENT_TIME = "target_date_before_current_time"
    ERR_TAKEOUT_PERIOD_NOT_AVAILABLE = "takeout_period_not_available"
    ERR_TEMPORARY_CLOSED = "temporary_closed"
    ERR_NO_BUSINESS_HOURS = "no_business_hours"
    ERR_STORE_MENU_NOT_AVAILABLE = "store_menu_not_available"
    ERR_COOKING_TIME_NOT_AVAILABLE = "cooking_time_not_available"


@dataclass
class ValidationResult:
    """バリデーション結果"""

    valid: bool
    message: str = ""
    error_kind: PickupTimeErrorKind | None = None
    data: dict[str, Any] = field(default_factory=dict)
