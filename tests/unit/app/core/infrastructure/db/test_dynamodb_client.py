"""DynamoDBクライアントのテスト"""

from unittest.mock import AsyncMock, patch

import pytest
from botocore.exceptions import ClientError

from app.core.infrastructure.db.dynamodb_client import SessionDynamoClient


class TestSessionDynamoClient:
    """SessionDynamoClientのテスト"""

    @pytest.fixture
    def client(self):
        """テスト用のクライアントインスタンス"""
        return SessionDynamoClient()

    @pytest.mark.asyncio
    async def test_put_item_success(self, client):
        """put_itemの正常系テスト"""
        # モックの設定
        mock_table = AsyncMock()
        mock_resource = AsyncMock()
        mock_resource.Table = AsyncMock(return_value=mock_table)
        mock_resource.__aenter__ = AsyncMock(return_value=mock_resource)
        mock_resource.__aexit__ = AsyncMock(return_value=None)

        with patch.object(client._session, "resource", return_value=mock_resource):
            # テスト実行
            await client.put_item("test_table", {"id": "123", "name": "test"})

            # 検証
            mock_resource.Table.assert_awaited_once_with("test_table")
            mock_table.put_item.assert_awaited_once_with(Item={"id": "123", "name": "test"})

    @pytest.mark.asyncio
    async def test_put_item_client_error(self, client):
        """put_itemのエラー処理テスト"""
        # モックの設定
        mock_table = AsyncMock()
        mock_resource = AsyncMock()
        mock_resource.Table = AsyncMock(return_value=mock_table)
        mock_resource.__aenter__ = AsyncMock(return_value=mock_resource)
        mock_resource.__aexit__ = AsyncMock(return_value=None)

        # エラーをシミュレート
        mock_table.put_item.side_effect = ClientError(
            {"Error": {"Code": "ValidationException", "Message": "Invalid item"}}, "PutItem"
        )

        with patch.object(client._session, "resource", return_value=mock_resource):
            # エラーが適切に処理されることを確認
            with pytest.raises(RuntimeError, match="DynamoDB put_item failed"):
                await client.put_item("test_table", {"id": "123"})

    @pytest.mark.asyncio
    async def test_get_item_found(self, client):
        """get_itemでアイテムが見つかる場合"""
        # モックの設定
        mock_table = AsyncMock()
        mock_resource = AsyncMock()
        mock_resource.Table = AsyncMock(return_value=mock_table)
        mock_resource.__aenter__ = AsyncMock(return_value=mock_resource)
        mock_resource.__aexit__ = AsyncMock(return_value=None)

        mock_table.get_item.return_value = {"Item": {"id": "123", "name": "test"}}

        with patch.object(client._session, "resource", return_value=mock_resource):
            # テスト実行
            result = await client.get_item("test_table", {"id": "123"})

            # 検証
            assert result == {"id": "123", "name": "test"}
            mock_resource.Table.assert_awaited_once_with("test_table")
            mock_table.get_item.assert_awaited_once_with(Key={"id": "123"})

    @pytest.mark.asyncio
    async def test_get_item_not_found(self, client):
        """get_itemでアイテムが見つからない場合"""
        # モックの設定
        mock_table = AsyncMock()
        mock_resource = AsyncMock()
        mock_resource.Table = AsyncMock(return_value=mock_table)
        mock_resource.__aenter__ = AsyncMock(return_value=mock_resource)
        mock_resource.__aexit__ = AsyncMock(return_value=None)

        mock_table.get_item.return_value = {}

        with patch.object(client._session, "resource", return_value=mock_resource):
            # テスト実行
            result = await client.get_item("test_table", {"id": "999"})

            # 検証
            assert result is None

    @pytest.mark.asyncio
    async def test_query_success(self, client):
        """queryの正常系テスト"""
        # モックの設定
        mock_table = AsyncMock()
        mock_resource = AsyncMock()
        mock_resource.Table = AsyncMock(return_value=mock_table)
        mock_resource.__aenter__ = AsyncMock(return_value=mock_resource)
        mock_resource.__aexit__ = AsyncMock(return_value=None)

        mock_table.query.return_value = {
            "Items": [
                {"session_id": "123", "timestamp": "2024-01-22T10:00:00Z"},
                {"session_id": "123", "timestamp": "2024-01-22T10:01:00Z"},
            ]
        }

        key_conditions = {"session_id": {"ComparisonOperator": "EQ", "AttributeValueList": ["123"]}}

        with patch.object(client._session, "resource", return_value=mock_resource):
            # テスト実行
            result = await client.query("test_table", key_conditions, scan_index_forward=True)

            # 検証
            assert len(result) == 2
            assert result[0]["session_id"] == "123"
            mock_table.query.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_query_with_index_and_limit(self, client):
        """インデックスと制限付きのqueryテスト"""
        # モックの設定
        mock_table = AsyncMock()
        mock_resource = AsyncMock()
        mock_resource.Table = AsyncMock(return_value=mock_table)
        mock_resource.__aenter__ = AsyncMock(return_value=mock_resource)
        mock_resource.__aexit__ = AsyncMock(return_value=None)

        mock_table.query.return_value = {"Items": [{"phone": "+810000000010", "store_id": "123"}]}

        key_conditions = {"phone": {"ComparisonOperator": "EQ", "AttributeValueList": ["+810000000010"]}}

        with patch.object(client._session, "resource", return_value=mock_resource):
            # テスト実行
            result = await client.query("test_table", key_conditions, index_name="phone-index", limit=1)

            # 検証
            assert len(result) == 1
            query_call = mock_table.query.await_args[1]
            assert query_call["IndexName"] == "phone-index"
            assert query_call["Limit"] == 1

    @pytest.mark.asyncio
    async def test_update_item_success(self, client):
        """update_itemの正常系テスト"""
        # モックの設定
        mock_table = AsyncMock()
        mock_resource = AsyncMock()
        mock_resource.Table = AsyncMock(return_value=mock_table)
        mock_resource.__aenter__ = AsyncMock(return_value=mock_resource)
        mock_resource.__aexit__ = AsyncMock(return_value=None)

        with patch.object(client._session, "resource", return_value=mock_resource):
            # テスト実行
            await client.update_item(
                "test_table",
                {"id": "123"},
                "SET #status = :status",
                {":status": "completed"},
            )

            # 検証
            mock_table.update_item.assert_awaited_once_with(
                Key={"id": "123"},
                UpdateExpression="SET #status = :status",
                ExpressionAttributeValues={":status": "completed"},
            )

    def test_local_dynamodb_configuration(self):
        """ローカルDynamoDB設定のテスト"""
        with patch.dict("os.environ", {"DYNAMODB_ENDPOINT_URL": "http://localhost:8000"}):
            client = SessionDynamoClient()
            assert client.endpoint_url == "http://localhost:8000"
            assert client._resource_params["endpoint_url"] == "http://localhost:8000"
            assert client._resource_params["aws_access_key_id"] == "dummy"
            assert client._resource_params["aws_secret_access_key"] == "dummy"

    def test_aws_dynamodb_configuration(self):
        """AWS DynamoDB設定のテスト"""
        with patch.dict("os.environ", {"DYNAMODB_ENDPOINT_URL": "https://dynamodb.ap-northeast-1.amazonaws.com"}):
            client = SessionDynamoClient()
            assert "endpoint_url" not in client._resource_params
            assert "aws_access_key_id" not in client._resource_params
            assert "aws_secret_access_key" not in client._resource_params
