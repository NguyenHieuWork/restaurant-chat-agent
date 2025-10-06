"""通話セッションリポジトリのインターフェース定義"""

from abc import ABC, abstractmethod

from app.core.models.call_session import CallSession, ConversationHistory


class CallSessionRepository(ABC):
    """通話セッションリポジトリのインターフェース"""

    @abstractmethod
    async def save_session(self, session: CallSession) -> None:
        """セッション情報を保存"""
        pass

    @abstractmethod
    async def get_session(self, session_id: str) -> CallSession | None:
        """セッション情報を取得"""
        pass

    @abstractmethod
    async def save_conversation_history(self, history: ConversationHistory) -> None:
        """会話履歴を保存"""
        pass

    @abstractmethod
    async def get_conversation_histories(self, session_id: str) -> list[ConversationHistory]:
        """セッションIDによる会話履歴の取得"""
        pass
