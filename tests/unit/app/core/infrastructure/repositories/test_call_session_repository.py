"""CallSessionRepositoryのテスト"""

from unittest.mock import AsyncMock

import pytest

from app.core.infrastructure.db.dynamodb_client import SessionDynamoClient
from app.core.infrastructure.repositories.call_session_repository import CallSessionRepository
from app.core.models.call_session import CallSession, ConversationHistory, ConversationState, SpeakerType


@pytest.mark.anyio
class TestCallSessionRepository:
    """CallSessionRepositoryのテスト"""

    @pytest.fixture
    def mock_dynamo_client(self):
        """モックのDynamoDBクライアント"""
        return AsyncMock(spec=SessionDynamoClient)

    @pytest.fixture
    def repository(self, mock_dynamo_client):
        """テスト用のリポジトリインスタンス"""
        return CallSessionRepository(mock_dynamo_client)

    @pytest.fixture
    def sample_call_session(self):
        """テスト用のCallSessionインスタンス"""
        return CallSession(
            session_id="test-123",
            auth_store_id=12345,
            caller_phone_number="+810000000018",
            created_at="2024-01-22T10:00:00Z",
            phone_time_seconds=300,
            conversation_state=ConversationState.ORDER_COMPLETED,
            external_data={"livekit": {"session_id": "lk-123", "room_name": "room-123", "participant_id": "p-123"}},
            updated_at="2024-01-22T10:05:00Z",
            recording_data_url="https://example.com/recording.mp3",
        )

    @pytest.fixture
    def sample_conversation_history(self):
        """テスト用のConversationHistoryインスタンス"""
        return ConversationHistory(
            session_id="test-123",
            timestamp="2024-01-22T10:00:30Z",
            speaker_type=SpeakerType.CUSTOMER,
            transcript="ハンバーガー1個お願いします",
        )

    async def test_save_session(self, repository, mock_dynamo_client, sample_call_session):
        """セッション保存のテスト"""
        # テスト実行
        await repository.save_session(sample_call_session)

        # 検証
        mock_dynamo_client.put_item.assert_awaited_once()
        call_args = mock_dynamo_client.put_item.await_args
        assert call_args[0][0] == "ai_call_sessions"
        assert call_args[0][1]["session_id"] == "test-123"
        assert call_args[0][1]["conversation_state"] == "ORDER_COMPLETED"

    async def test_get_session_found(self, repository, mock_dynamo_client):
        """セッション取得（見つかる場合）のテスト"""
        # モックの設定
        mock_dynamo_client.get_item.return_value = {
            "session_id": "test-456",
            "auth_store_id": 67890,
            "caller_phone_number": "+810000000019",
            "created_at": "2024-01-22T11:00:00Z",
            "phone_time_seconds": 150,
            "conversation_state": "TRANSFERRED",
            "external_data": {"livekit": {"session_id": "lk-456", "room_name": "room-456", "participant_id": "p-456"}},
            "updated_at": "2024-01-22T11:02:30Z",
        }

        # テスト実行
        session = await repository.get_session("test-456")

        # 検証
        assert session is not None
        assert session.session_id == "test-456"
        assert session.conversation_state == ConversationState.TRANSFERRED
        mock_dynamo_client.get_item.assert_awaited_once_with("ai_call_sessions", {"session_id": "test-456"})

    async def test_get_session_not_found(self, repository, mock_dynamo_client):
        """セッション取得（見つからない場合）のテスト"""
        # モックの設定
        mock_dynamo_client.get_item.return_value = None

        # テスト実行
        session = await repository.get_session("non-existent")

        # 検証
        assert session is None
        mock_dynamo_client.get_item.assert_awaited_once_with("ai_call_sessions", {"session_id": "non-existent"})

    async def test_save_conversation_history(self, repository, mock_dynamo_client, sample_conversation_history):
        """会話履歴保存のテスト"""
        # テスト実行
        await repository.save_conversation_history(sample_conversation_history)

        # 検証
        mock_dynamo_client.put_item.assert_awaited_once()
        call_args = mock_dynamo_client.put_item.await_args
        assert call_args[0][0] == "ai_call_conversations"
        assert call_args[0][1]["session_id"] == "test-123"
        assert call_args[0][1]["speaker_type"] == "customer"
        assert call_args[0][1]["transcript"] == "ハンバーガー1個お願いします"

    async def test_get_conversation_histories(self, repository, mock_dynamo_client):
        """会話履歴取得のテスト"""
        # モックの設定
        mock_dynamo_client.query.return_value = [
            {
                "session_id": "test-789",
                "timestamp": "2024-01-22T10:00:00Z",
                "speaker_type": "ai",
                "transcript": "お電話ありがとうございます",
            },
            {
                "session_id": "test-789",
                "timestamp": "2024-01-22T10:00:15Z",
                "speaker_type": "customer",
                "transcript": "テイクアウトお願いします",
            },
        ]

        # テスト実行
        histories = await repository.get_conversation_histories("test-789")

        # 検証
        assert len(histories) == 2
        assert histories[0].speaker_type == SpeakerType.AI
        assert histories[1].speaker_type == SpeakerType.CUSTOMER

        mock_dynamo_client.query.assert_awaited_once()
        call_args = mock_dynamo_client.query.await_args
        assert call_args[0][0] == "ai_call_conversations"
        assert call_args[1]["scan_index_forward"] is True

    async def test_get_conversation_histories_empty(self, repository, mock_dynamo_client):
        """会話履歴取得（空の場合）のテスト"""
        # モックの設定
        mock_dynamo_client.query.return_value = []

        # テスト実行
        histories = await repository.get_conversation_histories("no-history")

        # 検証
        assert histories == []
