"""CallSessionモデルのテスト"""

import pytest

from app.core.models.call_session import CallSession, ConversationHistory, ConversationState, SpeakerType


class TestConversationState:
    """ConversationStateのテスト"""

    def test_conversation_state_values(self):
        """会話状態の値が正しく定義されているか"""
        assert ConversationState.ORDER_COMPLETED.value == "ORDER_COMPLETED"
        assert ConversationState.CONVERSATION_COMPLETED.value == "CONVERSATION_COMPLETED"
        assert ConversationState.TRANSFERRED.value == "TRANSFERRED"
        assert ConversationState.INACTIVITY_TIMEOUT.value == "INACTIVITY_TIMEOUT"
        assert ConversationState.GLOBAL_TIMEOUT.value == "GLOBAL_TIMEOUT"
        assert ConversationState.SYSTEM_ERROR.value == "SYSTEM_ERROR"
        assert ConversationState.USER_DISCONNECTED.value == "USER_DISCONNECTED"
        assert ConversationState.CANCELLED.value == "CANCELLED"
        assert ConversationState.UNKNOWN.value == "UNKNOWN"
        assert ConversationState.COMPLETED.value == "COMPLETED"  # 後方互換性
        assert ConversationState.FAILED.value == "FAILED"  # 後方互換性


class TestSpeakerType:
    """SpeakerTypeのテスト"""

    def test_speaker_type_values(self):
        """発話者種別の値が正しく定義されているか"""
        assert SpeakerType.AI.value == "ai"
        assert SpeakerType.CUSTOMER.value == "customer"


class TestCallSession:
    """CallSessionのテスト"""

    def test_customer_name_field_exists(self):
        """customer_nameフィールドが存在し、初期値がNoneであることを確認"""
        session = CallSession(
            session_id="test-session-001",
            auth_store_id=123,
            caller_phone_number="+810000000006",
            created_at="2024-01-01T00:00:00Z",
            phone_time_seconds=0,
            conversation_state=ConversationState.ORDER_COMPLETED,
            external_data={},
            updated_at="2024-01-01T00:00:00Z",
        )
        assert hasattr(session, "customer_name")
        assert session.customer_name is None

    def test_to_dynamodb_item_with_customer_name(self):
        """customer_nameが設定されている場合、DynamoDBアイテムに含まれることを確認"""
        session = CallSession(
            session_id="test-session-001",
            auth_store_id=123,
            caller_phone_number="+810000000006",
            created_at="2024-01-01T00:00:00Z",
            phone_time_seconds=300,
            conversation_state=ConversationState.ORDER_COMPLETED,
            external_data={},
            updated_at="2024-01-01T00:05:00Z",
            customer_name="ヤマダタロウ",
        )
        item = session.to_dynamodb_item()
        assert item["customer_name"] == "ヤマダタロウ"

    def test_to_dynamodb_item_without_customer_name(self):
        """customer_nameがNoneの場合、DynamoDBアイテムに含まれないことを確認"""
        session = CallSession(
            session_id="test-session-001",
            auth_store_id=123,
            caller_phone_number="+810000000006",
            created_at="2024-01-01T00:00:00Z",
            phone_time_seconds=300,
            conversation_state=ConversationState.ORDER_COMPLETED,
            external_data={},
            updated_at="2024-01-01T00:05:00Z",
            customer_name=None,
        )
        item = session.to_dynamodb_item()
        assert "customer_name" not in item

    def test_from_dynamodb_item_with_customer_name(self):
        """DynamoDBアイテムにcustomer_nameが含まれる場合、正しく復元されることを確認"""
        item = {
            "session_id": "test-session-001",
            "auth_store_id": 123,
            "caller_phone_number": "+810000000006",
            "created_at": "2024-01-01T00:00:00Z",
            "phone_time_seconds": 300,
            "conversation_state": "ORDER_COMPLETED",
            "external_data": {},
            "updated_at": "2024-01-01T00:05:00Z",
            "customer_name": "スズキハナコ",
        }
        session = CallSession.from_dynamodb_item(item)
        assert session.customer_name == "スズキハナコ"

    def test_from_dynamodb_item_without_customer_name(self):
        """DynamoDBアイテムにcustomer_nameが含まれない場合、Noneとして復元されることを確認"""
        item = {
            "session_id": "test-session-001",
            "auth_store_id": 123,
            "caller_phone_number": "+810000000006",
            "created_at": "2024-01-01T00:00:00Z",
            "phone_time_seconds": 300,
            "conversation_state": "ORDER_COMPLETED",
            "external_data": {},
            "updated_at": "2024-01-01T00:05:00Z",
        }
        session = CallSession.from_dynamodb_item(item)
        assert session.customer_name is None

    @pytest.fixture
    def sample_call_session(self):
        """テスト用のCallSessionインスタンス"""
        return CallSession(
            session_id="test-session-123",
            auth_store_id=12345,
            caller_phone_number="+810000000006",
            created_at="2024-01-22T10:00:00Z",
            phone_time_seconds=300,
            conversation_state=ConversationState.ORDER_COMPLETED,
            external_data={"livekit": {"session_id": "lk-123", "room_name": "room-123", "participant_id": "p-123"}},
            updated_at="2024-01-22T10:05:00Z",
            recording_data_url="https://example.com/recording.mp3",
        )

    def test_to_dynamodb_item(self, sample_call_session):
        """DynamoDBアイテムへの変換"""
        item = sample_call_session.to_dynamodb_item()

        assert item["session_id"] == "test-session-123"
        assert item["auth_store_id"] == 12345
        assert item["caller_phone_number"] == "+810000000006"
        assert item["created_at"] == "2024-01-22T10:00:00Z"
        assert item["phone_time_seconds"] == 300
        assert item["conversation_state"] == "ORDER_COMPLETED"
        assert item["external_data"]["livekit"]["session_id"] == "lk-123"
        assert item["updated_at"] == "2024-01-22T10:05:00Z"
        assert item["recording_data_url"] == "https://example.com/recording.mp3"

    def test_to_dynamodb_item_without_recording_url(self, sample_call_session):
        """録音URLなしでのDynamoDBアイテム変換"""
        sample_call_session.recording_data_url = None
        item = sample_call_session.to_dynamodb_item()

        assert "recording_data_url" not in item

    def test_from_dynamodb_item(self):
        """DynamoDBアイテムからの復元"""
        item = {
            "session_id": "test-session-456",
            "auth_store_id": 67890,
            "caller_phone_number": "+810000000007",
            "created_at": "2024-01-22T11:00:00Z",
            "phone_time_seconds": 150,
            "conversation_state": "TRANSFERRED",
            "external_data": {"livekit": {"session_id": "lk-456", "room_name": "room-456", "participant_id": "p-456"}},
            "updated_at": "2024-01-22T11:02:30Z",
        }

        session = CallSession.from_dynamodb_item(item)

        assert session.session_id == "test-session-456"
        assert session.auth_store_id == 67890
        assert session.caller_phone_number == "+810000000007"
        assert session.created_at == "2024-01-22T11:00:00Z"
        assert session.phone_time_seconds == 150
        assert session.conversation_state == ConversationState.TRANSFERRED
        assert session.external_data["livekit"]["session_id"] == "lk-456"
        assert session.updated_at == "2024-01-22T11:02:30Z"
        assert session.recording_data_url is None

    def test_from_dynamodb_item_with_recording_url(self):
        """録音URL付きでのDynamoDBアイテムからの復元"""
        item = {
            "session_id": "test-session-789",
            "auth_store_id": 11111,
            "caller_phone_number": "+810000000008",
            "created_at": "2024-01-22T12:00:00Z",
            "phone_time_seconds": 500,
            "conversation_state": "CANCELLED",
            "external_data": {"livekit": {"session_id": "lk-789", "room_name": "room-789", "participant_id": "p-789"}},
            "updated_at": "2024-01-22T12:08:20Z",
            "recording_data_url": "https://example.com/rec2.mp3",
        }

        session = CallSession.from_dynamodb_item(item)
        assert session.recording_data_url == "https://example.com/rec2.mp3"


class TestConversationHistory:
    """ConversationHistoryのテスト"""

    @pytest.fixture
    def sample_conversation_history(self):
        """テスト用のConversationHistoryインスタンス"""
        return ConversationHistory(
            session_id="test-session-123",
            timestamp="2024-01-22T10:00:30Z",
            speaker_type=SpeakerType.CUSTOMER,
            transcript="ハンバーガー1個お願いします",
        )

    def test_to_dynamodb_item(self, sample_conversation_history):
        """DynamoDBアイテムへの変換"""
        item = sample_conversation_history.to_dynamodb_item()

        assert item["session_id"] == "test-session-123"
        assert item["timestamp"] == "2024-01-22T10:00:30Z"
        assert item["speaker_type"] == "customer"
        assert item["transcript"] == "ハンバーガー1個お願いします"

    def test_from_dynamodb_item(self):
        """DynamoDBアイテムからの復元"""
        item = {
            "session_id": "test-session-456",
            "timestamp": "2024-01-22T10:01:00Z",
            "speaker_type": "ai",
            "transcript": "承知いたしました。ハンバーガー1個ですね。",
        }

        history = ConversationHistory.from_dynamodb_item(item)

        assert history.session_id == "test-session-456"
        assert history.timestamp == "2024-01-22T10:01:00Z"
        assert history.speaker_type == SpeakerType.AI
        assert history.transcript == "承知いたしました。ハンバーガー1個ですね。"
