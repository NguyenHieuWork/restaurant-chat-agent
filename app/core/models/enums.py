"""共通のEnum定義"""

from enum import Enum


class DayOfWeek(Enum):
    """曜日を表すEnum"""

    MONDAY = 0
    TUESDAY = 1
    WEDNESDAY = 2
    THURSDAY = 3
    FRIDAY = 4
    SATURDAY = 5
    SUNDAY = 6


class TerminationReason(Enum):
    """内部処理用：セッション終了理由"""

    # 正常終了
    ORDER_COMPLETED = "order_completed"
    CONVERSATION_COMPLETED = "conversation_completed"
    TRANSFER = "transfer"

    # タイムアウト終了
    INACTIVITY_TIMEOUT = "inactivity_timeout"
    GLOBAL_TIMEOUT = "global_timeout"

    # エラー終了
    ERROR = "error"
    USER_DISCONNECTED = "user_disconnected"

    # 不明
    UNKNOWN = "unknown"
