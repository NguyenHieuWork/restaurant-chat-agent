"""DynamoDB client for session tables using aioboto3 for true async operations."""

import logging
import os
from typing import Any

import aioboto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


class SessionDynamoClient:
    """DynamoDB client for session and conversation tables."""

    def __init__(self, region_name: str = "ap-northeast-1"):
        """
        Initialize DynamoDB client.

        Args:
            region_name: AWS region name
        """
        self.region_name = region_name
        self.endpoint_url = os.getenv("DYNAMODB_ENDPOINT_URL", "http://localhost:8000")
        self._session = aioboto3.Session()

        # Configure connection parameters based on environment
        if self.endpoint_url == "http://localhost:8000":
            logger.info(f"Will connect to local DynamoDB at {self.endpoint_url}")
            self._resource_params = {
                "region_name": self.region_name,
                "endpoint_url": self.endpoint_url,
                "aws_access_key_id": "dummy",
                "aws_secret_access_key": "dummy",
            }
        else:
            logger.info("Will connect to AWS DynamoDB")
            self._resource_params = {
                "region_name": self.region_name,
            }

    async def put_item(self, table_name: str, item: dict[str, Any]) -> None:
        """Put an item into DynamoDB table using true async operations."""
        try:
            async with self._session.resource("dynamodb", **self._resource_params) as dynamodb:
                # aioboto3 v8.0.0+ requires await for Table()
                table = await dynamodb.Table(table_name)
                await table.put_item(Item=item)
        except ClientError as e:
            logger.error(f"Failed to put item to {table_name}: {e}")
            raise RuntimeError(f"DynamoDB put_item failed: {e}")

    async def get_item(self, table_name: str, key: dict[str, Any]) -> dict[str, Any] | None:
        """Get an item from DynamoDB table using true async operations."""
        try:
            async with self._session.resource("dynamodb", **self._resource_params) as dynamodb:
                # aioboto3 v8.0.0+ requires await for Table()
                table = await dynamodb.Table(table_name)
                response = await table.get_item(Key=key)
                return response.get("Item")
        except ClientError as e:
            logger.error(f"Failed to get item from {table_name}: {e}")
            raise RuntimeError(f"DynamoDB get_item failed: {e}")

    async def query(
        self,
        table_name: str,
        key_conditions: dict[str, Any],
        index_name: str | None = None,
        scan_index_forward: bool = True,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """Query items from DynamoDB table using true async operations."""
        try:
            async with self._session.resource("dynamodb", **self._resource_params) as dynamodb:
                # aioboto3 v8.0.0+ requires await for Table()
                table = await dynamodb.Table(table_name)

                # Build KeyConditionExpression
                key_expr_parts = []
                expr_attr_values = {}

                for key, condition in key_conditions.items():
                    if condition["ComparisonOperator"] == "EQ":
                        key_expr_parts.append(f"{key} = :{key}")
                        expr_attr_values[f":{key}"] = condition["AttributeValueList"][0]

                key_condition_expression = " AND ".join(key_expr_parts)

                query_params = {
                    "KeyConditionExpression": key_condition_expression,
                    "ExpressionAttributeValues": expr_attr_values,
                    "ScanIndexForward": scan_index_forward,
                }

                if index_name:
                    query_params["IndexName"] = index_name
                if limit:
                    query_params["Limit"] = limit

                response = await table.query(**query_params)
                return response.get("Items", [])

        except ClientError as e:
            logger.error(f"Failed to query {table_name}: {e}")
            raise RuntimeError(f"DynamoDB query failed: {e}")

    async def update_item(
        self,
        table_name: str,
        key: dict[str, Any],
        update_expression: str,
        expression_values: dict[str, Any],
    ) -> None:
        """Update an item in DynamoDB table using true async operations."""
        try:
            async with self._session.resource("dynamodb", **self._resource_params) as dynamodb:
                # aioboto3 v8.0.0+ requires await for Table()
                table = await dynamodb.Table(table_name)
                await table.update_item(
                    Key=key,
                    UpdateExpression=update_expression,
                    ExpressionAttributeValues=expression_values,
                )
        except ClientError as e:
            logger.error(f"Failed to update item in {table_name}: {e}")
            raise RuntimeError(f"DynamoDB update_item failed: {e}")
