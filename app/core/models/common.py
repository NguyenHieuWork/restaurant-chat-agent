"""共通のEnum、エラー定義など"""

from enum import Enum


class AgentType(Enum):
    """エージェントのタイプ"""

    ROUTER = "router"
    PHONE_ORDER = "phone_order"
    # 将来の拡張用
    # INQUIRY = "inquiry"
    # RESERVATION = "reservation"


class TerminationReason(Enum):
    """セッション終了理由"""

    CONVERSATION_COMPLETED = "conversation_completed"
    ORDER_COMPLETED = "order_completed"
    TRANSFER_COMPLETED = "transfer_completed"
    USER_HANGUP = "user_hangup"
    AGENT_ERROR = "agent_error"
    TIMEOUT = "timeout"
    INACTIVITY = "inactivity"
    RETRY_LIMIT_EXCEEDED = "retry_limit_exceeded"


class SessionState(Enum):
    """セッションの状態"""

    INITIALIZING = "initializing"
    ACTIVE = "active"
    TERMINATING = "terminating"
    TERMINATED = "terminated"
