# IAM resources for Retool to access AI Call DynamoDB tables

# IAM Policy for DynamoDB read access
resource "aws_iam_policy" "retool_dynamodb_read" {
  name        = "${local.name_prefix}-retool-dynamodb-read"
  path        = "/"
  description = "IAM policy for Retool to read AI Call DynamoDB tables"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "dynamodb:DescribeTable",
          "dynamodb:GetItem",
          "dynamodb:Query",
          "dynamodb:Scan",
          "dynamodb:BatchGetItem",
          "dynamodb:DescribeTimeToLive",
          "dynamodb:ListTagsOfResource"
        ]
        Resource = [
          aws_dynamodb_table.stores.arn,
          aws_dynamodb_table.sessions.arn,
          aws_dynamodb_table.session_conversations.arn,
          "${aws_dynamodb_table.stores.arn}/index/*",
          "${aws_dynamodb_table.sessions.arn}/index/*"
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "dynamodb:ListTables",
          "dynamodb:DescribeLimits"
        ]
        Resource = "*"
      }
    ]
  })

  tags = {
    Name        = "${local.name_prefix}-retool-dynamodb-read"
    Environment = var.env
    Project     = var.project
    Purpose     = "Retool DynamoDB Access"
  }
}

# IAM User for Retool
resource "aws_iam_user" "retool_dynamodb_user" {
  name = "${local.name_prefix}-retool-dynamodb-user"
  path = "/"

  tags = {
    Name        = "${local.name_prefix}-retool-dynamodb-user"
    Environment = var.env
    Project     = var.project
    Purpose     = "Retool DynamoDB Access"
  }
}

# Attach policy to user
resource "aws_iam_user_policy_attachment" "retool_dynamodb_user_policy" {
  user       = aws_iam_user.retool_dynamodb_user.name
  policy_arn = aws_iam_policy.retool_dynamodb_read.arn
}

# Outputs for Retool configuration
output "retool_iam_user" {
  value = {
    user_arn  = aws_iam_user.retool_dynamodb_user.arn
    user_name = aws_iam_user.retool_dynamodb_user.name
  }
  description = "IAM user details for Retool"
}