# DynamoDB Tables for Keystone Living

# Tenants Table
resource "aws_dynamodb_table" "tenants" {
  name         = "${local.prefix}-Tenants"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "unit_number"

  attribute {
    name = "unit_number"
    type = "S"
  }

  attribute {
    name = "tenant_id"
    type = "S"
  }

  global_secondary_index {
    name            = "TenantIdIndex"
    hash_key        = "tenant_id"
    projection_type = "ALL"
  }

  point_in_time_recovery {
    enabled = false # Save costs
  }

  server_side_encryption {
    enabled = true
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-Tenants"
  })
}

# Payments Table
resource "aws_dynamodb_table" "payments" {
  name         = "${local.prefix}-Payments"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "transaction_id"

  attribute {
    name = "transaction_id"
    type = "S"
  }

  attribute {
    name = "unit_number"
    type = "S"
  }

  attribute {
    name = "timestamp"
    type = "S"
  }

  global_secondary_index {
    name            = "UnitNumberTimestampIndex"
    hash_key        = "unit_number"
    range_key       = "timestamp"
    projection_type = "ALL"
  }

  point_in_time_recovery {
    enabled = false
  }

  server_side_encryption {
    enabled = true
  }

  ttl {
    attribute_name = "ttl"
    enabled        = false # Keep payment records indefinitely
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-Payments"
  })
}

# Maintenance Requests Table
resource "aws_dynamodb_table" "maintenance" {
  name         = "${local.prefix}-Maintenance"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "request_id"

  attribute {
    name = "request_id"
    type = "S"
  }

  attribute {
    name = "unit_number"
    type = "S"
  }

  attribute {
    name = "created_at"
    type = "S"
  }

  global_secondary_index {
    name            = "UnitNumberCreatedAtIndex"
    hash_key        = "unit_number"
    range_key       = "created_at"
    projection_type = "ALL"
  }

  point_in_time_recovery {
    enabled = false
  }

  server_side_encryption {
    enabled = true
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-Maintenance"
  })
}

# Leases Table
resource "aws_dynamodb_table" "leases" {
  name         = "${local.prefix}-Leases"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "unit_number"

  attribute {
    name = "unit_number"
    type = "S"
  }

  attribute {
    name = "tenant_id"
    type = "S"
  }

  global_secondary_index {
    name            = "TenantIdIndex"
    hash_key        = "tenant_id"
    projection_type = "ALL"
  }

  point_in_time_recovery {
    enabled = false
  }

  server_side_encryption {
    enabled = true
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-Leases"
  })
}

# Call Logs Table
resource "aws_dynamodb_table" "call_logs" {
  name         = "${local.prefix}-CallLogs"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "call_id"

  attribute {
    name = "call_id"
    type = "S"
  }

  attribute {
    name = "timestamp"
    type = "S"
  }

  global_secondary_index {
    name            = "TimestampIndex"
    hash_key        = "timestamp"
    projection_type = "ALL"
  }

  point_in_time_recovery {
    enabled = false
  }

  server_side_encryption {
    enabled = true
  }

  ttl {
    attribute_name = "ttl"
    enabled        = true # Auto-delete old call logs after 90 days
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-CallLogs"
  })
}
