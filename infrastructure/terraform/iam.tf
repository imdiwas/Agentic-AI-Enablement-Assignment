# IAM Roles and Policies for KEYSAI Infrastructure

# Lambda Execution Role
resource "aws_iam_role" "lambda_execution" {
  name = "${local.prefix}-lambda-execution-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
      }
    ]
  })

  tags = local.common_tags
}

# Lambda Policy for DynamoDB Access
resource "aws_iam_role_policy" "lambda_dynamodb" {
  name = "${local.prefix}-lambda-dynamodb-policy"
  role = aws_iam_role.lambda_execution.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "dynamodb:GetItem",
          "dynamodb:PutItem",
          "dynamodb:UpdateItem",
          "dynamodb:Query",
          "dynamodb:Scan",
          "dynamodb:DeleteItem"
        ]
        Resource = [
          aws_dynamodb_table.tenants.arn,
          aws_dynamodb_table.payments.arn,
          aws_dynamodb_table.maintenance.arn,
          aws_dynamodb_table.leases.arn,
          aws_dynamodb_table.call_logs.arn,
          "${aws_dynamodb_table.tenants.arn}/index/*",
          "${aws_dynamodb_table.payments.arn}/index/*",
          "${aws_dynamodb_table.maintenance.arn}/index/*",
          "${aws_dynamodb_table.leases.arn}/index/*",
          "${aws_dynamodb_table.call_logs.arn}/index/*"
        ]
      }
    ]
  })
}

# Lambda CloudWatch Logs Policy
resource "aws_iam_role_policy_attachment" "lambda_logs" {
  role       = aws_iam_role.lambda_execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# Lambda VPC Execution Policy (for embedding service to reach vector DB)
resource "aws_iam_role_policy_attachment" "lambda_vpc" {
  role       = aws_iam_role.lambda_execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

# Bedrock Agent Execution Role
resource "aws_iam_role" "bedrock_agent" {
  name = "${local.prefix}-bedrock-agent-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "bedrock.amazonaws.com"
        }
      }
    ]
  })

  tags = local.common_tags
}

# Bedrock Model Invocation Policy
resource "aws_iam_role_policy" "bedrock_model_invocation" {
  name = "${local.prefix}-bedrock-model-policy"
  role = aws_iam_role.bedrock_agent.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "bedrock:InvokeModel",
          "bedrock:InvokeModelWithResponseStream"
        ]
        Resource = [
          "arn:aws:bedrock:${local.region}::foundation-model/anthropic.claude-3-haiku-20240307-v1:0",
          "arn:aws:bedrock:${local.region}::foundation-model/*"
        ]
      }
    ]
  })
}

# Bedrock CloudWatch Logs Policy
resource "aws_iam_role_policy" "bedrock_logs" {
  name = "${local.prefix}-bedrock-logs-policy"
  role = aws_iam_role.bedrock_agent.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ]
        Resource = "${aws_cloudwatch_log_group.agent_runtime.arn}:*"
      }
    ]
  })
}

# ECS Task Execution Role (for AgentCore Runtime container)
resource "aws_iam_role" "ecs_task_execution" {
  name = "${local.prefix}-ecs-task-execution-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "ecs-tasks.amazonaws.com"
        }
      }
    ]
  })

  tags = local.common_tags
}

# ECS Task Execution Policy
resource "aws_iam_role_policy_attachment" "ecs_task_execution" {
  role       = aws_iam_role.ecs_task_execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

# ECS Task Role (permissions the container needs at runtime)
resource "aws_iam_role" "ecs_task" {
  name = "${local.prefix}-ecs-task-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "ecs-tasks.amazonaws.com"
        }
      }
    ]
  })

  tags = local.common_tags
}

# ECS Task Policy - Bedrock Access
resource "aws_iam_role_policy" "ecs_task_bedrock" {
  name = "${local.prefix}-ecs-bedrock-policy"
  role = aws_iam_role.ecs_task.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "bedrock:InvokeModel",
          "bedrock:InvokeModelWithResponseStream",
          "bedrock:ApplyGuardrail"
        ]
        Resource = "*"
      }
    ]
  })
}

# ECS Task Policy - Lambda Invocation (for MCP tools)
resource "aws_iam_role_policy" "ecs_task_lambda" {
  name = "${local.prefix}-ecs-lambda-policy"
  role = aws_iam_role.ecs_task.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "lambda:InvokeFunction"
        ]
        Resource = "arn:aws:lambda:${local.region}:${local.account_id}:function:${local.prefix}-*"
      }
    ]
  })
}

# ECS Task Policy - CloudWatch Logs
resource "aws_iam_role_policy" "ecs_task_logs" {
  name = "${local.prefix}-ecs-logs-policy"
  role = aws_iam_role.ecs_task.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ]
        Resource = "*"
      }
    ]
  })
}

# Amazon Connect Service Role
resource "aws_iam_role" "connect" {
  name = "${local.prefix}-connect-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "connect.amazonaws.com"
        }
      }
    ]
  })

  tags = local.common_tags
}

# Connect Policy - Lex Integration
resource "aws_iam_role_policy" "connect_lex" {
  name = "${local.prefix}-connect-lex-policy"
  role = aws_iam_role.connect.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "lex:RecognizeText",
          "lex:RecognizeUtterance",
          "lex:PostContent",
          "lex:PostText"
        ]
        Resource = "arn:aws:lex:${local.region}:${local.account_id}:bot-alias/*"
      }
    ]
  })
}

# Connect Policy - Lambda Invocation
resource "aws_iam_role_policy" "connect_lambda" {
  name = "${local.prefix}-connect-lambda-policy"
  role = aws_iam_role.connect.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "lambda:InvokeFunction"
        ]
        Resource = "arn:aws:lambda:${local.region}:${local.account_id}:function:${local.prefix}-*"
      }
    ]
  })
}

# Connect Policy - Cases
resource "aws_iam_role_policy" "connect_cases" {
  name = "${local.prefix}-connect-cases-policy"
  role = aws_iam_role.connect.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "cases:CreateCase",
          "cases:UpdateCase",
          "cases:GetCase"
        ]
        Resource = "*"
      }
    ]
  })
}

# Lex Service Role
resource "aws_iam_role" "lex" {
  name = "${local.prefix}-lex-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "lexv2.amazonaws.com"
        }
      }
    ]
  })

  tags = local.common_tags
}

# Lex Policy - Polly for Voice
resource "aws_iam_role_policy" "lex_polly" {
  name = "${local.prefix}-lex-polly-policy"
  role = aws_iam_role.lex.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "polly:SynthesizeSpeech"
        ]
        Resource = "*"
      }
    ]
  })
}

# EC2 Instance Role for Vector DB
resource "aws_iam_role" "ec2_vector_db" {
  name = "${local.prefix}-ec2-vector-db-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "ec2.amazonaws.com"
        }
      }
    ]
  })

  tags = local.common_tags
}

# EC2 Instance Profile
resource "aws_iam_instance_profile" "vector_db" {
  name = "${local.prefix}-vector-db-profile"
  role = aws_iam_role.ec2_vector_db.name

  tags = local.common_tags
}

# EC2 CloudWatch Policy
resource "aws_iam_role_policy_attachment" "ec2_cloudwatch" {
  role       = aws_iam_role.ec2_vector_db.name
  policy_arn = "arn:aws:iam::aws:policy/CloudWatchAgentServerPolicy"
}

# EC2 SSM Policy (for Systems Manager access)
resource "aws_iam_role_policy_attachment" "ec2_ssm" {
  role       = aws_iam_role.ec2_vector_db.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}
