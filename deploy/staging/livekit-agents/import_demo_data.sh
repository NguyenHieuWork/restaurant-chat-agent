#!/bin/bash
# import_demo_data.sh
# DynamoDBにデモデータをインポートするスクリプト

set -e

# 設定
REGION="ap-northeast-1"
TABLE_PREFIX="stg-camelaicall"

echo "Starting demo data import to DynamoDB..."
echo "Region: $REGION"
echo "Table prefix: $TABLE_PREFIX"
echo ""

# ai_call_stores.jsonをインポート
echo "Importing stores data..."
aws dynamodb put-item \
    --table-name "${TABLE_PREFIX}-stores" \
    --item '{
        "auth_store_id": {"N": "1"},
        "called_phone_number": {"S": "+811234567890"},
        "forwarding_phone_number": {"S": "+811234567890"},
        "store_name": {"S": "８番らーめん 泉ヶ丘店"},
        "store_name_kana": {"S": "ハチバンラーメン イズミガオカテン"},
        "cooking_time": {"N": "30"},
        "takeout_start_days_offset": {"N": "0"},
        "takeout_end_days_offset": {"N": "10"},
        "store_state": {"S": "accepting"},
        "created_at": {"S": "2025-06-10 10:00:00"}
    }' \
    --region $REGION

echo "✅ Stores data imported successfully"
echo ""

# インポート結果を確認
echo "Verifying imported data..."
aws dynamodb get-item \
    --table-name "${TABLE_PREFIX}-stores" \
    --key '{"auth_store_id": {"N": "1"}}' \
    --region $REGION \
    --output json | jq -r '.Item.store_name.S' || echo "Failed to verify"

echo ""
echo "Demo data import completed!"