"""店舗情報リポジトリの実装"""

import logging

from botocore.exceptions import ClientError

from app.core.config import get_settings
from app.core.infrastructure.db.dynamodb_client import SessionDynamoClient
from app.core.interfaces.repositories.store_repository import StoreRepository as IStoreRepository
from app.core.models.store import AiCallStore

logger = logging.getLogger(__name__)


class StoreRepository(IStoreRepository):
    """店舗情報リポジトリの実装"""

    def __init__(self, dynamo_client: SessionDynamoClient):
        """
        Args:
            dynamo_client: DynamoDBクライアント
        """
        self.dynamo_client = dynamo_client
        settings = get_settings()
        self.table_name = settings.dynamodb_table_stores

    async def get_store_by_phone(self, called_phone_number: str) -> AiCallStore | None:
        """
        電話番号で店舗情報を取得（GSI使用）

        Args:
            called_phone_number: 着信番号

        Returns:
            AiCallStore if found, None otherwise
        """
        try:
            logger.info(f"Querying store by phone number: {called_phone_number}")

            key_condition = {
                "called_phone_number": {"ComparisonOperator": "EQ", "AttributeValueList": [called_phone_number]}
            }

            items = await self.dynamo_client.query(
                self.table_name,
                key_conditions=key_condition,
                index_name="called_phone_number-index",  # GSI name
                limit=1,
            )

            if not items:
                logger.warning(f"No store found for phone number: {called_phone_number}")
                return None

            store = AiCallStore.from_dynamo_item(items[0])
            logger.info(f"Found store: {store}")
            return store

        except ClientError as e:
            logger.error(f"DynamoDB query failed: {e}")
            raise RuntimeError(f"Failed to query store by phone: {e}")
        except Exception as e:
            logger.error(f"Unexpected error querying store: {e}")
            raise RuntimeError(f"Failed to query store: {e}")

    async def get_store_by_id(self, auth_store_id: int) -> AiCallStore | None:
        """
        店舗IDで店舗情報を取得（Primary Key）

        Args:
            auth_store_id: 店舗ID

        Returns:
            AiCallStore if found, None otherwise
        """
        try:
            logger.info(f"Getting store by ID: {auth_store_id}")

            item = await self.dynamo_client.get_item(self.table_name, {"auth_store_id": auth_store_id})

            if not item:
                logger.warning(f"No store found for ID: {auth_store_id}")
                return None

            store = AiCallStore.from_dynamo_item(item)
            logger.info(f"Found store: {store}")
            return store

        except ClientError as e:
            logger.error(f"DynamoDB get_item failed: {e}")
            raise RuntimeError(f"Failed to get store by ID: {e}")
        except Exception as e:
            logger.error(f"Unexpected error getting store: {e}")
            raise RuntimeError(f"Failed to get store: {e}")
