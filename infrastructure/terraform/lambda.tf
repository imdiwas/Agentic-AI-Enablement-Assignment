# Lambda Functions for KEYSAI Tools

# Lambda Layer for common dependencies (optional but recommended)
resource "aws_lambda_layer_version" "common_dependencies" {
  filename            = "lambda_layer.zip" # You'll need to create this
  layer_name          = "${local.prefix}-common-deps"
  compatible_runtimes = ["python3.11", "python3.12"]
  description         = "Common dependencies for KEYSAI Lambda functions"

  lifecycle {
    ignore_changes = [filename]
  }
}

# 1. Verify Tenant Lambda
resource "aws_lambda_function" "verify_tenant" {
  filename         = "placeholder_lambda.zip" # Placeholder - will be updated with actual code
  function_name    = "${local.prefix}-verify-tenant"
  role             = aws_iam_role.lambda_execution.arn
  handler          = "index.handler"
  runtime          = "python3.11"
  timeout          = 30
  memory_size      = 256
  source_code_hash = filebase64sha256("placeholder_lambda.zip")

  environment {
    variables = {
      TENANTS_TABLE = aws_dynamodb_table.tenants.name
      ENVIRONMENT   = var.environment
    }
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.lambda_tools.name
  }

  tracing_config {
    mode = var.enable_xray ? "Active" : "PassThrough"
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-verify-tenant"
    Tool = "verify_tenant"
  })

  lifecycle {
    ignore_changes = [filename, source_code_hash]
  }
}

# 2. Process Rent Payment Lambda
resource "aws_lambda_function" "process_rent_payment" {
  filename         = "placeholder_lambda.zip"
  function_name    = "${local.prefix}-process-rent-payment"
  role             = aws_iam_role.lambda_execution.arn
  handler          = "index.handler"
  runtime          = "python3.11"
  timeout          = 30
  memory_size      = 256
  source_code_hash = filebase64sha256("placeholder_lambda.zip")

  environment {
    variables = {
      PAYMENTS_TABLE = aws_dynamodb_table.payments.name
      TENANTS_TABLE  = aws_dynamodb_table.tenants.name
      ENVIRONMENT    = var.environment
    }
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.lambda_tools.name
  }

  tracing_config {
    mode = var.enable_xray ? "Active" : "PassThrough"
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-process-rent-payment"
    Tool = "process_rent_payment"
  })

  lifecycle {
    ignore_changes = [filename, source_code_hash]
  }
}

# 3. Get Payment History Lambda
resource "aws_lambda_function" "get_payment_history" {
  filename         = "placeholder_lambda.zip"
  function_name    = "${local.prefix}-get-payment-history"
  role             = aws_iam_role.lambda_execution.arn
  handler          = "index.handler"
  runtime          = "python3.11"
  timeout          = 30
  memory_size      = 256
  source_code_hash = filebase64sha256("placeholder_lambda.zip")

  environment {
    variables = {
      PAYMENTS_TABLE = aws_dynamodb_table.payments.name
      ENVIRONMENT    = var.environment
    }
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.lambda_tools.name
  }

  tracing_config {
    mode = var.enable_xray ? "Active" : "PassThrough"
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-get-payment-history"
    Tool = "get_payment_history"
  })

  lifecycle {
    ignore_changes = [filename, source_code_hash]
  }
}

# 4. Submit Maintenance Request Lambda
resource "aws_lambda_function" "submit_maintenance_request" {
  filename         = "placeholder_lambda.zip"
  function_name    = "${local.prefix}-submit-maintenance-request"
  role             = aws_iam_role.lambda_execution.arn
  handler          = "index.handler"
  runtime          = "python3.11"
  timeout          = 30
  memory_size      = 256
  source_code_hash = filebase64sha256("placeholder_lambda.zip")

  environment {
    variables = {
      MAINTENANCE_TABLE = aws_dynamodb_table.maintenance.name
      ENVIRONMENT       = var.environment
    }
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.lambda_tools.name
  }

  tracing_config {
    mode = var.enable_xray ? "Active" : "PassThrough"
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-submit-maintenance-request"
    Tool = "submit_maintenance_request"
  })

  lifecycle {
    ignore_changes = [filename, source_code_hash]
  }
}

# 5. Check Maintenance Status Lambda
resource "aws_lambda_function" "check_maintenance_status" {
  filename         = "placeholder_lambda.zip"
  function_name    = "${local.prefix}-check-maintenance-status"
  role             = aws_iam_role.lambda_execution.arn
  handler          = "index.handler"
  runtime          = "python3.11"
  timeout          = 30
  memory_size      = 256
  source_code_hash = filebase64sha256("placeholder_lambda.zip")

  environment {
    variables = {
      MAINTENANCE_TABLE = aws_dynamodb_table.maintenance.name
      ENVIRONMENT       = var.environment
    }
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.lambda_tools.name
  }

  tracing_config {
    mode = var.enable_xray ? "Active" : "PassThrough"
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-check-maintenance-status"
    Tool = "check_maintenance_status"
  })

  lifecycle {
    ignore_changes = [filename, source_code_hash]
  }
}

# 6. Get Lease Details Lambda
resource "aws_lambda_function" "get_lease_details" {
  filename         = "placeholder_lambda.zip"
  function_name    = "${local.prefix}-get-lease-details"
  role             = aws_iam_role.lambda_execution.arn
  handler          = "index.handler"
  runtime          = "python3.11"
  timeout          = 30
  memory_size      = 256
  source_code_hash = filebase64sha256("placeholder_lambda.zip")

  environment {
    variables = {
      LEASES_TABLE  = aws_dynamodb_table.leases.name
      TENANTS_TABLE = aws_dynamodb_table.tenants.name
      ENVIRONMENT   = var.environment
    }
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.lambda_tools.name
  }

  tracing_config {
    mode = var.enable_xray ? "Active" : "PassThrough"
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-get-lease-details"
    Tool = "get_lease_details"
  })

  lifecycle {
    ignore_changes = [filename, source_code_hash]
  }
}

# 7. Initiate Lease Renewal Lambda
resource "aws_lambda_function" "initiate_lease_renewal" {
  filename         = "placeholder_lambda.zip"
  function_name    = "${local.prefix}-initiate-lease-renewal"
  role             = aws_iam_role.lambda_execution.arn
  handler          = "index.handler"
  runtime          = "python3.11"
  timeout          = 30
  memory_size      = 256
  source_code_hash = filebase64sha256("placeholder_lambda.zip")

  environment {
    variables = {
      LEASES_TABLE  = aws_dynamodb_table.leases.name
      TENANTS_TABLE = aws_dynamodb_table.tenants.name
      ENVIRONMENT   = var.environment
    }
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.lambda_tools.name
  }

  tracing_config {
    mode = var.enable_xray ? "Active" : "PassThrough"
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-initiate-lease-renewal"
    Tool = "initiate_lease_renewal"
  })

  lifecycle {
    ignore_changes = [filename, source_code_hash]
  }
}

# 8. Log Call Outcome Lambda
resource "aws_lambda_function" "log_call_outcome" {
  filename         = "placeholder_lambda.zip"
  function_name    = "${local.prefix}-log-call-outcome"
  role             = aws_iam_role.lambda_execution.arn
  handler          = "index.handler"
  runtime          = "python3.11"
  timeout          = 30
  memory_size      = 256
  source_code_hash = filebase64sha256("placeholder_lambda.zip")

  environment {
    variables = {
      CALL_LOGS_TABLE = aws_dynamodb_table.call_logs.name
      ENVIRONMENT     = var.environment
    }
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.lambda_tools.name
  }

  tracing_config {
    mode = var.enable_xray ? "Active" : "PassThrough"
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-log-call-outcome"
    Tool = "log_call_outcome"
  })

  lifecycle {
    ignore_changes = [filename, source_code_hash]
  }
}

# 9. Embedding Service Lambda (Container-based)
resource "aws_lambda_function" "embedding_service" {
  function_name = "${local.prefix}-embedding-service"
  role          = aws_iam_role.lambda_execution.arn
  package_type  = "Image"
  image_uri     = "${aws_ecr_repository.embedding_model.repository_url}:latest"
  timeout       = 60
  memory_size   = 2048 # Needs more memory for the model

  environment {
    variables = {
      MODEL_NAME  = "sentence-transformers/all-MiniLM-L6-v2"
      ENVIRONMENT = var.environment
    }
  }

  vpc_config {
    subnet_ids         = [aws_subnet.public.id]
    security_group_ids = [aws_security_group.vector_db.id]
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.lambda_tools.name
  }

  tracing_config {
    mode = var.enable_xray ? "Active" : "PassThrough"
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-embedding-service"
    Tool = "embedding_service"
  })

  lifecycle {
    ignore_changes = [image_uri]
  }
}

# 10. RAG Retrieval Lambda (queries vector DB)
resource "aws_lambda_function" "rag_retrieval" {
  filename         = "placeholder_lambda.zip"
  function_name    = "${local.prefix}-rag-retrieval"
  role             = aws_iam_role.lambda_execution.arn
  handler          = "index.handler"
  runtime          = "python3.11"
  timeout          = 30
  memory_size      = 512
  source_code_hash = filebase64sha256("placeholder_lambda.zip")

  environment {
    variables = {
      QDRANT_HOST        = aws_instance.vector_db.private_ip
      QDRANT_PORT        = "6333"
      COLLECTION_NAME    = "keystone_policies"
      EMBEDDING_FUNCTION = aws_lambda_function.embedding_service.function_name
      ENVIRONMENT        = var.environment
    }
  }

  vpc_config {
    subnet_ids         = [aws_subnet.public.id]
    security_group_ids = [aws_security_group.vector_db.id]
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.lambda_tools.name
  }

  tracing_config {
    mode = var.enable_xray ? "Active" : "PassThrough"
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-rag-retrieval"
    Tool = "rag_retrieval"
  })

  lifecycle {
    ignore_changes = [filename, source_code_hash]
  }
}

# Lambda invoke permission for embedding service to call itself
resource "aws_lambda_permission" "rag_to_embedding" {
  statement_id  = "AllowRAGToInvokeEmbedding"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.embedding_service.function_name
  principal     = "lambda.amazonaws.com"
  source_arn    = aws_lambda_function.rag_retrieval.arn
}
