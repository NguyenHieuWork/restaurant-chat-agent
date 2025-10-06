#!/bin/bash
# ECRへのデプロイスクリプト

set -e

# 設定
AWS_REGION="${AWS_REGION:-ap-northeast-1}"
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
ECR_REPOSITORY="stg-camelaicall-voice-agent"
ECR_URI="$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/$ECR_REPOSITORY"
TIMESTAMP=$(date +%Y%m%d-%H%M%S)
PLATFORM="${PLATFORM:-linux/arm64}"

echo "=== ECR Deployment Script ==="
echo "Region: $AWS_REGION"
echo "Account: $AWS_ACCOUNT_ID"
echo "Repository: $ECR_REPOSITORY"
echo "Platform: $PLATFORM"
echo ""

# ECRへのログイン
echo "Logging in to ECR..."
aws ecr get-login-password --region $AWS_REGION | \
    docker login --username AWS --password-stdin $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com

# イメージのビルド
echo "Building Docker image..."
docker build -t $ECR_REPOSITORY .

# タグ付け
echo "Tagging image..."
docker tag $ECR_REPOSITORY:latest $ECR_URI:$TIMESTAMP

# プッシュ
echo "Pushing image to ECR..."
docker push $ECR_URI:$TIMESTAMP

echo ""
echo "=== Deployment Complete ==="
echo "Images pushed:"
echo "  - $ECR_URI:$TIMESTAMP"
