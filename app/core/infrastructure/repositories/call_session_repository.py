"""通話セッションリポジトリの実装"""

from app.core.config import get_settings
from app.core.infrastructure.db.dynamodb_client import SessionDynamoClient
from app.core.interfaces.repositories.call_session_repository import CallSessionRepository as ICallSessionRepository
from app.core.models.call_session import CallSession, ConversationHistory


class CallSessionRepository(ICallSessionRepository):
    """通話セッションリポジトリの実装"""

    def __init__(self, dynamo_client: SessionDynamoClient):
        """
        Args:
            dynamo_client: DynamoDBクライアント
        """
        self.dynamo_client = dynamo_client
        settings = get_settings()
        self.sessions_table = settings.dynamodb_table_sessions
        self.conversations_table = settings.dynamodb_table_conversations

    async def save_session(self, session: CallSession) -> None:
        """セッション情報を保存"""
        item = session.to_dynamodb_item()
        await self.dynamo_client.put_item(self.sessions_table, item)

    async def get_session(self, session_id: str) -> CallSession | None:
        """セッション情報を取得"""
        key = {"session_id": session_id}
        result = await self.dynamo_client.get_item(self.sessions_table, key)

        if result:
            return CallSession.from_dynamodb_item(result)
        return None

    async def save_conversation_history(self, history: ConversationHistory) -> None:
        """会話履歴を保存"""
        item = history.to_dynamodb_item()
        await self.dynamo_client.put_item(self.conversations_table, item)

    async def get_conversation_histories(self, session_id: str) -> list[ConversationHistory]:
        """セッションIDによる会話履歴の取得"""
        key_condition = {"session_id": {"ComparisonOperator": "EQ", "AttributeValueList": [session_id]}}

        results = await self.dynamo_client.query(
            self.conversations_table,
            key_conditions=key_condition,
            scan_index_forward=True,  # timestamp昇順
        )

        return [ConversationHistory.from_dynamodb_item(item) for item in results]
