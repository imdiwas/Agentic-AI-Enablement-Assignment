# Amazon Connect Instance and Resources

# Amazon Connect Instance
resource "aws_connect_instance" "keysai" {
  identity_management_type = "CONNECT_MANAGED"
  inbound_calls_enabled    = true
  instance_alias           = "${local.prefix}-connect"
  outbound_calls_enabled   = false

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-connect-instance"
  })
}

# Enable Contact Lens (for call recording and analytics)
resource "aws_connect_instance_storage_config" "call_recordings" {
  instance_id   = aws_connect_instance.keysai.id
  resource_type = "CALL_RECORDINGS"

  storage_config {
    storage_type = "S3"

    s3_config {
      bucket_name   = aws_s3_bucket.connect_data.id
      bucket_prefix = "CallRecordings"

      encryption_config {
        encryption_type = "KMS"
        key_id          = aws_kms_key.connect.arn
      }
    }
  }
}

# S3 Bucket for Connect Data
resource "aws_s3_bucket" "connect_data" {
  bucket = "${local.prefix}-connect-data"

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-connect-data"
  })
}

# S3 Bucket Versioning
resource "aws_s3_bucket_versioning" "connect_data" {
  bucket = aws_s3_bucket.connect_data.id

  versioning_configuration {
    status = "Enabled"
  }
}

# S3 Bucket Encryption
resource "aws_s3_bucket_server_side_encryption_configuration" "connect_data" {
  bucket = aws_s3_bucket.connect_data.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.connect.arn
    }
  }
}

# S3 Bucket Public Access Block
resource "aws_s3_bucket_public_access_block" "connect_data" {
  bucket = aws_s3_bucket.connect_data.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# KMS Key for Connect Encryption
resource "aws_kms_key" "connect" {
  description             = "KMS key for ${local.prefix} Connect encryption"
  deletion_window_in_days = 7
  enable_key_rotation     = true

  tags = local.common_tags
}

resource "aws_kms_alias" "connect" {
  name          = "alias/${local.prefix}-connect"
  target_key_id = aws_kms_key.connect.key_id
}

# Connect Hours of Operation - Business Hours
resource "aws_connect_hours_of_operation" "business_hours" {
  instance_id = aws_connect_instance.keysai.id
  name        = "${local.prefix}-business-hours"
  description = "Monday to Friday 9AM-6PM, Saturday 10AM-4PM"
  time_zone   = "America/New_York"

  config {
    day = "MONDAY"
    end_time {
      hours   = 18
      minutes = 0
    }
    start_time {
      hours   = 9
      minutes = 0
    }
  }

  config {
    day = "TUESDAY"
    end_time {
      hours   = 18
      minutes = 0
    }
    start_time {
      hours   = 9
      minutes = 0
    }
  }

  config {
    day = "WEDNESDAY"
    end_time {
      hours   = 18
      minutes = 0
    }
    start_time {
      hours   = 9
      minutes = 0
    }
  }

  config {
    day = "THURSDAY"
    end_time {
      hours   = 18
      minutes = 0
    }
    start_time {
      hours   = 9
      minutes = 0
    }
  }

  config {
    day = "FRIDAY"
    end_time {
      hours   = 18
      minutes = 0
    }
    start_time {
      hours   = 9
      minutes = 0
    }
  }

  config {
    day = "SATURDAY"
    end_time {
      hours   = 16
      minutes = 0
    }
    start_time {
      hours   = 10
      minutes = 0
    }
  }

  tags = local.common_tags
}

# Connect Queue - General
resource "aws_connect_queue" "general" {
  instance_id           = aws_connect_instance.keysai.id
  name                  = "${local.prefix}-general-queue"
  description           = "General tenant support queue"
  hours_of_operation_id = aws_connect_hours_of_operation.business_hours.hours_of_operation_id

  tags = local.common_tags
}

# Connect Queue - Emergency
resource "aws_connect_queue" "emergency" {
  instance_id           = aws_connect_instance.keysai.id
  name                  = "${local.prefix}-emergency-queue"
  description           = "Emergency escalation queue"
  hours_of_operation_id = aws_connect_hours_of_operation.business_hours.hours_of_operation_id

  tags = local.common_tags
}

# Connect Routing Profile
resource "aws_connect_routing_profile" "agent" {
  instance_id               = aws_connect_instance.keysai.id
  name                      = "${local.prefix}-agent-routing"
  description               = "Routing profile for escalated calls"
  default_outbound_queue_id = aws_connect_queue.general.queue_id

  media_concurrencies {
    channel     = "VOICE"
    concurrency = 1
  }

  queue_configs {
    channel  = "VOICE"
    delay    = 0
    priority = 1
    queue_id = aws_connect_queue.general.queue_id
  }

  queue_configs {
    channel  = "VOICE"
    delay    = 0
    priority = 2
    queue_id = aws_connect_queue.emergency.queue_id
  }

  tags = local.common_tags
}

# Lambda Permission for Connect to Invoke Lambda Functions
resource "aws_lambda_permission" "connect_invocation" {
  for_each = {
    verify_tenant              = aws_lambda_function.verify_tenant.function_name
    process_rent_payment       = aws_lambda_function.process_rent_payment.function_name
    get_payment_history        = aws_lambda_function.get_payment_history.function_name
    submit_maintenance_request = aws_lambda_function.submit_maintenance_request.function_name
    check_maintenance_status   = aws_lambda_function.check_maintenance_status.function_name
    get_lease_details          = aws_lambda_function.get_lease_details.function_name
    initiate_lease_renewal     = aws_lambda_function.initiate_lease_renewal.function_name
    log_call_outcome           = aws_lambda_function.log_call_outcome.function_name
  }

  statement_id  = "AllowConnectInvocation-${each.key}"
  action        = "lambda:InvokeFunction"
  function_name = each.value
  principal     = "connect.amazonaws.com"
  source_arn    = aws_connect_instance.keysai.arn
}

# Associate Lex Bot with Connect Instance
# Note: Create bot alias first via Console/CLI, then run this association
# Uncomment after bot alias is created:
#
# resource "aws_connect_bot_association" "keysai" {
#   instance_id = aws_connect_instance.keysai.id
#
#   lex_bot {
#     lex_region = var.aws_region
#     name       = aws_lexv2models_bot.keysai.name
#   }
# }

# Connect Lambda Function Association
resource "aws_connect_lambda_function_association" "tools" {
  for_each = {
    verify_tenant              = aws_lambda_function.verify_tenant.arn
    process_rent_payment       = aws_lambda_function.process_rent_payment.arn
    get_payment_history        = aws_lambda_function.get_payment_history.arn
    submit_maintenance_request = aws_lambda_function.submit_maintenance_request.arn
    check_maintenance_status   = aws_lambda_function.check_maintenance_status.arn
    get_lease_details          = aws_lambda_function.get_lease_details.arn
    initiate_lease_renewal     = aws_lambda_function.initiate_lease_renewal.arn
    log_call_outcome           = aws_lambda_function.log_call_outcome.arn
  }

  function_arn = each.value
  instance_id  = aws_connect_instance.keysai.id
}

# Note: Contact Flows are complex JSON structures that are typically created
# in the Connect console and then exported. They should be stored as JSON files
# and imported into Terraform using aws_connect_contact_flow resource.
# Example structure:
#
# resource "aws_connect_contact_flow" "main" {
#   instance_id = aws_connect_instance.keysai.id
#   name        = "${local.prefix}-main-flow"
#   description = "Main contact flow for KEYSAI"
#   type        = "CONTACT_FLOW"
#   content     = file("${path.module}/contact_flows/main_flow.json")
#   
#   tags = local.common_tags
# }

# CloudWatch Log Group for Connect
resource "aws_cloudwatch_log_group" "connect" {
  name              = "/aws/connect/${local.prefix}"
  retention_in_days = 7

  tags = local.common_tags
}
