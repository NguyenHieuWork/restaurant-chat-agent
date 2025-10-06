"""AiCallStoreモデルのテスト"""

import pytest

from app.core.models.store import AiCallStore


class TestAiCallStore:
    """AiCallStoreのテスト"""

    @pytest.fixture
    def sample_ai_call_store(self):
        """テスト用のAiCallStoreインスタンス"""
        return AiCallStore(
            auth_store_id=12345,
            called_phone_number="+810000000011",
            forwarding_phone_number="+810000000012",
            cooking_time=15,
            takeout_start_days_offset=0,
            takeout_end_days_offset=7,
            store_name="テスト店舗",
            store_name_kana="テストテンポ",
            store_state="accepting",
            created_at="2024-01-22T10:00:00Z",
        )

    def test_from_dynamo_item(self):
        """DynamoDBアイテムからの生成"""
        item = {
            "auth_store_id": "67890",
            "called_phone_number": "+810000000013",
            "forwarding_phone_number": "+810000000014",
            "cooking_time": "20",
            "takeout_start_days_offset": "1",
            "takeout_end_days_offset": "14",
            "store_name": "テスト店舗２",
            "store_name_kana": "テストテンポニ",
            "store_state": "preparing",
            "created_at": "2024-01-22T11:00:00Z",
        }

        store = AiCallStore.from_dynamo_item(item)

        assert store.auth_store_id == 67890
        assert store.called_phone_number == "+810000000013"
        assert store.forwarding_phone_number == "+810000000014"
        assert store.cooking_time == 20
        assert store.takeout_start_days_offset == 1
        assert store.takeout_end_days_offset == 14
        assert store.store_name == "テスト店舗２"
        assert store.store_name_kana == "テストテンポニ"
        assert store.store_state == "preparing"
        assert store.created_at == "2024-01-22T11:00:00Z"

    def test_to_dynamo_item(self, sample_ai_call_store):
        """DynamoDBアイテムへの変換"""
        item = sample_ai_call_store.to_dynamo_item()

        assert item["auth_store_id"] == 12345
        assert item["called_phone_number"] == "+810000000011"
        assert item["forwarding_phone_number"] == "+810000000012"
        assert item["cooking_time"] == 15
        assert item["takeout_start_days_offset"] == 0
        assert item["takeout_end_days_offset"] == 7
        assert item["store_name"] == "テスト店舗"
        assert item["store_name_kana"] == "テストテンポ"
        assert item["store_state"] == "accepting"
        assert item["created_at"] == "2024-01-22T10:00:00Z"

    def test_str_representation(self, sample_ai_call_store):
        """文字列表現のテスト"""
        str_repr = str(sample_ai_call_store)
        assert str_repr == "AiCallStore(id=12345, phone=+810000000011)"
