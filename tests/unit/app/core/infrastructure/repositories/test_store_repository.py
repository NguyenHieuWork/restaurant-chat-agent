"""StoreRepositoryのテスト"""

from unittest.mock import AsyncMock

import pytest
from botocore.exceptions import ClientError

from app.core.infrastructure.db.dynamodb_client import SessionDynamoClient
from app.core.infrastructure.repositories.store_repository import StoreRepository


@pytest.mark.anyio
class TestStoreRepository:
    """StoreRepositoryのテスト"""

    @pytest.fixture
    def mock_dynamo_client(self):
        """モックのDynamoDBクライアント"""
        return AsyncMock(spec=SessionDynamoClient)

    @pytest.fixture
    def repository(self, mock_dynamo_client):
        """テスト用のリポジトリインスタンス"""
        return StoreRepository(mock_dynamo_client)

    @pytest.fixture
    def sample_store_dict(self):
        """テスト用の店舗データ（辞書形式）"""
        return {
            "auth_store_id": 12345,
            "called_phone_number": "+810000000015",
            "forwarding_phone_number": "+810000000016",
            "cooking_time": 15,
            "takeout_start_days_offset": 0,
            "takeout_end_days_offset": 7,
            "store_name": "テスト店舗",
            "store_name_kana": "テストテンポ",
            "store_state": "accepting",
            "created_at": "2024-01-22T10:00:00Z",
        }

    async def test_get_store_by_phone_found(self, repository, mock_dynamo_client, sample_store_dict):
        """電話番号による店舗取得（見つかる場合）のテスト"""
        # モックの設定
        mock_dynamo_client.query.return_value = [sample_store_dict]

        # テスト実行
        store = await repository.get_store_by_phone("+810000000015")

        # 検証
        assert store is not None
        assert store.auth_store_id == 12345
        assert store.called_phone_number == "+810000000015"
        assert store.forwarding_phone_number == "+810000000016"

        mock_dynamo_client.query.assert_awaited_once()
        call_args = mock_dynamo_client.query.await_args
        assert call_args[0][0] == "ai_call_stores"
        assert call_args[1]["index_name"] == "called_phone_number-index"
        assert call_args[1]["limit"] == 1

    async def test_get_store_by_phone_not_found(self, repository, mock_dynamo_client):
        """電話番号による店舗取得（見つからない場合）のテスト"""
        # モックの設定
        mock_dynamo_client.query.return_value = []

        # テスト実行
        store = await repository.get_store_by_phone("+810000000017")

        # 検証
        assert store is None

    async def test_get_store_by_phone_client_error(self, repository, mock_dynamo_client):
        """電話番号による店舗取得（DynamoDBエラー）のテスト"""
        # モックの設定
        mock_dynamo_client.query.side_effect = ClientError(
            {"Error": {"Code": "ValidationException", "Message": "Invalid query"}}, "Query"
        )

        # テスト実行
        with pytest.raises(RuntimeError, match="Failed to query store by phone"):
            await repository.get_store_by_phone("+810000000015")

    async def test_get_store_by_phone_unexpected_error(self, repository, mock_dynamo_client):
        """電話番号による店舗取得（予期しないエラー）のテスト"""
        # モックの設定
        mock_dynamo_client.query.side_effect = ValueError("Unexpected error")

        # テスト実行
        with pytest.raises(RuntimeError, match="Failed to query store"):
            await repository.get_store_by_phone("+810000000015")

    async def test_get_store_by_id_found(self, repository, mock_dynamo_client, sample_store_dict):
        """店舗IDによる店舗取得（見つかる場合）のテスト"""
        # モックの設定
        mock_dynamo_client.get_item.return_value = sample_store_dict

        # テスト実行
        store = await repository.get_store_by_id(12345)

        # 検証
        assert store is not None
        assert store.auth_store_id == 12345
        assert store.cooking_time == 15

        mock_dynamo_client.get_item.assert_awaited_once_with("ai_call_stores", {"auth_store_id": 12345})

    async def test_get_store_by_id_not_found(self, repository, mock_dynamo_client):
        """店舗IDによる店舗取得（見つからない場合）のテスト"""
        # モックの設定
        mock_dynamo_client.get_item.return_value = None

        # テスト実行
        store = await repository.get_store_by_id(99999)

        # 検証
        assert store is None

    async def test_get_store_by_id_client_error(self, repository, mock_dynamo_client):
        """店舗IDによる店舗取得（DynamoDBエラー）のテスト"""
        # モックの設定
        mock_dynamo_client.get_item.side_effect = ClientError(
            {"Error": {"Code": "ResourceNotFoundException", "Message": "Table not found"}}, "GetItem"
        )

        # テスト実行
        with pytest.raises(RuntimeError, match="Failed to get store by ID"):
            await repository.get_store_by_id(12345)

    async def test_get_store_by_id_unexpected_error(self, repository, mock_dynamo_client):
        """店舗IDによる店舗取得（予期しないエラー）のテスト"""
        # モックの設定
        mock_dynamo_client.get_item.side_effect = ValueError("Unexpected error")

        # テスト実行
        with pytest.raises(RuntimeError, match="Failed to get store"):
            await repository.get_store_by_id(12345)
