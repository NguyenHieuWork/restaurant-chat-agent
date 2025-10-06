"""セッション関連のデータモデル"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .common import AgentType, SessionState, TerminationReason
from .menu import OrderItem
from .store import StoreInfo


@dataclass
class SessionUserData:
    """セッション中にエージェント間で共有されるユーザーデータ"""

    session_id: str
    participant_identity: str | None = None
    phone_number: str | None = None
    current_agent: AgentType = AgentType.ROUTER
    session_state: SessionState = SessionState.INITIALIZING
    termination_reason: TerminationReason | None = None

    # 店舗情報（メニューデータはリポジトリで管理）
    store_info: StoreInfo | None = None
    auth_store_id: int | None = None

    # 注文情報
    order_datetime: datetime | None = None
    order_datetime_display: str | None = None

    # 注文商品情報
    order_items: list[OrderItem] = field(default_factory=list)
    total_amount: int = 0

    # 注文者情報
    customer_name: str | None = None
    customer_name_confirmed: bool = False

    # 注文確定フラグ（暫定）
    order_confirmed: bool = False

    # エージェント固有のデータを格納
    agent_data: dict[str, Any] = field(default_factory=dict)

    # リトライ管理
    retry_counts: dict[str, int] = field(default_factory=dict)

    # 会話完了フラグ
    conversation_completed: bool = False

    # タイムスタンプ
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def update_agent(self, agent_type: AgentType) -> None:
        """現在のエージェントを更新"""
        self.current_agent = agent_type
        self.updated_at = datetime.now()

    def set_termination_reason(self, reason: TerminationReason) -> None:
        """終了理由を設定"""
        self.termination_reason = reason
        self.session_state = SessionState.TERMINATING
        self.updated_at = datetime.now()

    def get_agent_data(self, agent_type: AgentType) -> dict[str, Any]:
        """特定のエージェントのデータを取得"""
        key = agent_type.value
        if key not in self.agent_data:
            self.agent_data[key] = {}
        return self.agent_data[key]

    def set_agent_data(self, agent_type: AgentType, data: dict[str, Any]) -> None:
        """特定のエージェントのデータを設定"""
        key = agent_type.value
        self.agent_data[key] = data
        self.updated_at = datetime.now()

    async def increment_retry(self, retry_key: str) -> int:
        """リトライ回数を増加させる

        Args:
            retry_key: リトライの種類を示すキー

        Returns:
            増加後のリトライ回数
        """
        if retry_key not in self.retry_counts:
            self.retry_counts[retry_key] = 0
        self.retry_counts[retry_key] += 1
        self.updated_at = datetime.now()
        return self.retry_counts[retry_key]

    async def reset_retry(self, retry_key: str) -> None:
        """特定のリトライカウントをリセット

        Args:
            retry_key: リトライの種類を示すキー
        """
        if retry_key in self.retry_counts:
            self.retry_counts[retry_key] = 0
            self.updated_at = datetime.now()

    async def set_conversation_completed(self, completed: bool) -> None:
        """会話完了フラグを設定

        Args:
            completed: 完了フラグ
        """
        self.conversation_completed = completed
        if completed:
            self.session_state = SessionState.TERMINATING
        self.updated_at = datetime.now()

    def mark_conversation_completed(self) -> None:
        """会話を完了済みとしてマーク（同期版）"""
        self.conversation_completed = True
        self.session_state = SessionState.TERMINATING
        self.updated_at = datetime.now()
