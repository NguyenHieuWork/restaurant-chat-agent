#!/bin/bash

set -e

echo "Waiting for DynamoDB Local to be ready..."
until aws dynamodb list-tables --endpoint-url http://dynamodb-local:8000 --region ap-northeast-1 --no-cli-pager 2>/dev/null; do
  echo "Waiting for DynamoDB..."
  sleep 2
done

# Check if table exists
echo "Checking if table exists..."
if aws dynamodb describe-table \
  --endpoint-url http://dynamodb-local:8000 \
  --region ap-northeast-1 \
  --table-name ai_call_stores \
  --no-cli-pager 2>/dev/null; then
  echo "Table already exists, skipping creation"
else
  echo "Creating table..."
  aws dynamodb create-table \
    --endpoint-url http://dynamodb-local:8000 \
    --region ap-northeast-1 \
    --cli-input-json file:///scripts/table-definition.json \
    --no-cli-pager

  echo "Seeding initial data..."
  # 各レコードを個別に投入
  aws dynamodb put-item \
    --endpoint-url http://dynamodb-local:8000 \
    --region ap-northeast-1 \
    --table-name ai_call_stores \
    --item '{"auth_store_id": {"N": "1"}, "called_phone_number": {"S": "+815012345678"}, "forwarding_phone_number": {"S": "+815098765432"}, "cooking_time": {"N": "15"}, "takeout_start_days_offset": {"N": "0"}, "takeout_end_days_offset": {"N": "7"}, "created_at": {"S": "2025-01-10T09:00:00Z"}, "store_name": {"S": "テスト店舗１"}, "store_name_kana": {"S": "テストテンポイチ"}, "store_state": {"S": "accepting"}}' \
    --no-cli-pager
  
  aws dynamodb put-item \
    --endpoint-url http://dynamodb-local:8000 \
    --region ap-northeast-1 \
    --table-name ai_call_stores \
    --item '{"auth_store_id": {"N": "2"}, "called_phone_number": {"S": "+815011111111"}, "forwarding_phone_number": {"S": "+815022222222"}, "cooking_time": {"N": "20"}, "takeout_start_days_offset": {"N": "0"}, "takeout_end_days_offset": {"N": "14"}, "created_at": {"S": "2025-01-10T09:30:00Z"}, "store_name": {"S": "テスト店舗２"}, "store_name_kana": {"S": "テストテンポニ"}, "store_state": {"S": "accepting"}}' \
    --no-cli-pager
  
  aws dynamodb put-item \
    --endpoint-url http://dynamodb-local:8000 \
    --region ap-northeast-1 \
    --table-name ai_call_stores \
    --item '{"auth_store_id": {"N": "3"}, "called_phone_number": {"S": "+815033333333"}, "forwarding_phone_number": {"S": "+815044444444"}, "cooking_time": {"N": "25"}, "takeout_start_days_offset": {"N": "1"}, "takeout_end_days_offset": {"N": "7"}, "created_at": {"S": "2025-01-10T10:00:00Z"}, "store_name": {"S": "テスト店舗３"}, "store_name_kana": {"S": "テストテンポサン"}, "store_state": {"S": "preparing"}}' \
    --no-cli-pager
fi

# Create ai_call_sessions table
echo "Creating ai_call_sessions table..."
if aws dynamodb describe-table \
  --endpoint-url http://dynamodb-local:8000 \
  --region ap-northeast-1 \
  --table-name ai_call_sessions \
  --no-cli-pager 2>/dev/null; then
  echo "ai_call_sessions table already exists, skipping creation"
else
  aws dynamodb create-table \
    --endpoint-url http://dynamodb-local:8000 \
    --region ap-northeast-1 \
    --table-name ai_call_sessions \
    --attribute-definitions \
        AttributeName=session_id,AttributeType=S \
        AttributeName=auth_store_id,AttributeType=N \
        AttributeName=caller_phone_number,AttributeType=S \
        AttributeName=created_at,AttributeType=S \
    --key-schema \
        AttributeName=session_id,KeyType=HASH \
    --global-secondary-indexes \
        '[
            {
                "IndexName": "GSI1",
                "KeySchema": [
                    {"AttributeName": "auth_store_id", "KeyType": "HASH"},
                    {"AttributeName": "created_at", "KeyType": "RANGE"}
                ],
                "Projection": {"ProjectionType": "ALL"},
                "ProvisionedThroughput": {"ReadCapacityUnits": 5, "WriteCapacityUnits": 5}
            },
            {
                "IndexName": "GSI2",
                "KeySchema": [
                    {"AttributeName": "caller_phone_number", "KeyType": "HASH"},
                    {"AttributeName": "created_at", "KeyType": "RANGE"}
                ],
                "Projection": {"ProjectionType": "ALL"},
                "ProvisionedThroughput": {"ReadCapacityUnits": 5, "WriteCapacityUnits": 5}
            }
        ]' \
    --provisioned-throughput ReadCapacityUnits=5,WriteCapacityUnits=5 \
    --no-cli-pager
fi

# Create ai_call_conversations table
echo "Creating ai_call_conversations table..."
if aws dynamodb describe-table \
  --endpoint-url http://dynamodb-local:8000 \
  --region ap-northeast-1 \
  --table-name ai_call_conversations \
  --no-cli-pager 2>/dev/null; then
  echo "ai_call_conversations table already exists, skipping creation"
else
  aws dynamodb create-table \
    --endpoint-url http://dynamodb-local:8000 \
    --region ap-northeast-1 \
    --table-name ai_call_conversations \
    --attribute-definitions \
        AttributeName=session_id,AttributeType=S \
        AttributeName=timestamp,AttributeType=S \
    --key-schema \
        AttributeName=session_id,KeyType=HASH \
        AttributeName=timestamp,KeyType=RANGE \
    --provisioned-throughput ReadCapacityUnits=5,WriteCapacityUnits=5 \
    --no-cli-pager
fi

echo "DynamoDB setup completed successfully!"