"""ExternalDataモデルのテスト"""

import pytest

from app.core.models.call_session_external_data import ExternalData, LiveKitData


class TestLiveKitData:
    """LiveKitDataのテスト"""

    @pytest.fixture
    def sample_livekit_data(self):
        """テスト用のLiveKitDataインスタンス"""
        return LiveKitData(
            session_id="lk-session-123",
            room_name="room-abc",
            participant_id="participant-xyz",
        )

    def test_to_dict(self, sample_livekit_data):
        """辞書形式への変換"""
        data_dict = sample_livekit_data.to_dict()

        assert data_dict["session_id"] == "lk-session-123"
        assert data_dict["room_name"] == "room-abc"
        assert data_dict["participant_id"] == "participant-xyz"

    def test_from_dict(self):
        """辞書からの生成"""
        data_dict = {
            "session_id": "lk-session-456",
            "room_name": "room-def",
            "participant_id": "participant-uvw",
        }

        livekit_data = LiveKitData.from_dict(data_dict)

        assert livekit_data.session_id == "lk-session-456"
        assert livekit_data.room_name == "room-def"
        assert livekit_data.participant_id == "participant-uvw"


class TestExternalData:
    """ExternalDataのテスト"""

    @pytest.fixture
    def sample_external_data(self):
        """テスト用のExternalDataインスタンス"""
        livekit_data = LiveKitData(
            session_id="lk-session-999",
            room_name="room-test",
            participant_id="participant-test",
        )
        return ExternalData(livekit=livekit_data)

    def test_to_dict(self, sample_external_data):
        """辞書形式への変換"""
        data_dict = sample_external_data.to_dict()

        assert "livekit" in data_dict
        assert data_dict["livekit"]["session_id"] == "lk-session-999"
        assert data_dict["livekit"]["room_name"] == "room-test"
        assert data_dict["livekit"]["participant_id"] == "participant-test"

    def test_from_dict(self):
        """辞書からの生成"""
        data_dict = {
            "livekit": {
                "session_id": "lk-session-888",
                "room_name": "room-production",
                "participant_id": "participant-prod",
            }
        }

        external_data = ExternalData.from_dict(data_dict)

        assert external_data.livekit.session_id == "lk-session-888"
        assert external_data.livekit.room_name == "room-production"
        assert external_data.livekit.participant_id == "participant-prod"
