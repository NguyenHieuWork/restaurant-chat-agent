# DynamoDB Tables for AI Call Backend

# 1. stores table
resource "aws_dynamodb_table" "stores" {
  name         = "${local.name_prefix}-stores"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "auth_store_id"

  attribute {
    name = "auth_store_id"
    type = "N"
  }

  attribute {
    name = "called_phone_number"
    type = "S"
  }

  # GSI for called_phone_number lookup
  global_secondary_index {
    name            = "called_phone_number-index"
    hash_key        = "called_phone_number"
    projection_type = "ALL"
  }

  tags = {
    Name        = "${local.name_prefix}-stores"
    Environment = var.env
    Project     = var.project
  }
}

# 2. sessions table
resource "aws_dynamodb_table" "sessions" {
  name         = "${local.name_prefix}-sessions"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "session_id"

  attribute {
    name = "session_id"
    type = "S"
  }

  attribute {
    name = "auth_store_id"
    type = "N"
  }

  attribute {
    name = "caller_phone_number"
    type = "S"
  }

  attribute {
    name = "created_at"
    type = "S"
  }

  # GSI1: auth_store_id (PK), created_at (SK)
  global_secondary_index {
    name            = "auth_store_id-created_at-index"
    hash_key        = "auth_store_id"
    range_key       = "created_at"
    projection_type = "ALL"
  }

  # GSI2: caller_phone_number (PK), created_at (SK)
  global_secondary_index {
    name            = "caller_phone_number-created_at-index"
    hash_key        = "caller_phone_number"
    range_key       = "created_at"
    projection_type = "ALL"
  }

  tags = {
    Name        = "${local.name_prefix}-sessions"
    Environment = var.env
    Project     = var.project
  }
}

# 3. session-conversations table
resource "aws_dynamodb_table" "session_conversations" {
  name         = "${local.name_prefix}-session-conversations"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "session_id"
  range_key    = "timestamp"

  attribute {
    name = "session_id"
    type = "S"
  }

  attribute {
    name = "timestamp"
    type = "S"
  }

  tags = {
    Name        = "${local.name_prefix}-session-conversations"
    Environment = var.env
    Project     = var.project
  }
}

# Outputs for application configuration
output "dynamodb_tables" {
  value = {
    stores = {
      name = aws_dynamodb_table.stores.name
      arn  = aws_dynamodb_table.stores.arn
    }
    sessions = {
      name = aws_dynamodb_table.sessions.name
      arn  = aws_dynamodb_table.sessions.arn
    }
    session_conversations = {
      name = aws_dynamodb_table.session_conversations.name
      arn  = aws_dynamodb_table.session_conversations.arn
    }
  }
}