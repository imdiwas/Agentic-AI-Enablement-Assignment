# State tables (on-demand billing). Keys and indexes match layer3-tools/tests/conftest.py.

resource "aws_dynamodb_table" "tenants" {
  name         = "${local.prefix}-Tenants"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "unit_number"

  attribute {
    name = "unit_number"
    type = "S"
  }
}

resource "aws_dynamodb_table" "leases" {
  name         = "${local.prefix}-Leases"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "unit_number"

  attribute {
    name = "unit_number"
    type = "S"
  }
}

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
    name = "created_at"
    type = "S"
  }

  global_secondary_index {
    name            = "unit_number-created_at-index"
    projection_type = "ALL"

    key_schema {
      attribute_name = "unit_number"
      key_type       = "HASH"
    }
    key_schema {
      attribute_name = "created_at"
      key_type       = "RANGE"
    }
  }
}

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
    name            = "unit_number-created_at-index"
    projection_type = "ALL"

    key_schema {
      attribute_name = "unit_number"
      key_type       = "HASH"
    }
    key_schema {
      attribute_name = "created_at"
      key_type       = "RANGE"
    }
  }
}

# One item per call: outcome (log_call_outcome tool) plus token usage and cost (agent).
resource "aws_dynamodb_table" "call_logs" {
  name         = "${local.prefix}-CallLogs"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "call_id"

  attribute {
    name = "call_id"
    type = "S"
  }

  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }
}

# Agent conversation state per call (expires after 24 hours).
resource "aws_dynamodb_table" "sessions" {
  name         = "${local.prefix}-Sessions"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "session_id"

  attribute {
    name = "session_id"
    type = "S"
  }

  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }
}
