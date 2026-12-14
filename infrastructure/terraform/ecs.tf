# ECS Cluster and Service for AgentCore Runtime

# ECS Cluster
resource "aws_ecs_cluster" "agent_runtime" {
  name = "${local.prefix}-agent-runtime-cluster"

  setting {
    name  = "containerInsights"
    value = "enabled"
  }

  configuration {
    execute_command_configuration {
      logging = "OVERRIDE"

      log_configuration {
        cloud_watch_log_group_name = aws_cloudwatch_log_group.ecs_exec.name
      }
    }
  }

  tags = local.common_tags
}

# CloudWatch Log Group for ECS Exec
resource "aws_cloudwatch_log_group" "ecs_exec" {
  name              = "/aws/ecs/${local.prefix}/exec"
  retention_in_days = 7

  tags = local.common_tags
}

# CloudWatch Log Group for Agent Runtime Container
resource "aws_cloudwatch_log_group" "agent_runtime_container" {
  name              = "/aws/ecs/${local.prefix}/agent-runtime"
  retention_in_days = 7

  tags = local.common_tags
}

# ECS Task Definition for Agent Runtime
resource "aws_ecs_task_definition" "agent_runtime" {
  family                   = "${local.prefix}-agent-runtime"
  network_mode             = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                      = "512"  # 0.5 vCPU - cost-optimized
  memory                   = "1024" # 1 GB - cost-optimized
  execution_role_arn       = aws_iam_role.ecs_task_execution.arn
  task_role_arn            = aws_iam_role.ecs_task.arn

  container_definitions = jsonencode([
    {
      name      = "agent-runtime"
      image     = "${aws_ecr_repository.agent_runtime.repository_url}:latest"
      essential = true

      portMappings = [
        {
          containerPort = 8080
          protocol      = "tcp"
        }
      ]

      environment = [
        {
          name  = "AWS_REGION"
          value = var.aws_region
        },
        {
          name  = "ENVIRONMENT"
          value = var.environment
        },
        {
          name  = "BEDROCK_MODEL_ID"
          value = "anthropic.claude-3-haiku-20240307-v1:0"
        },
        {
          name  = "GUARDRAIL_ID"
          value = aws_bedrock_guardrail.keysai.guardrail_id
        },
        {
          name  = "GUARDRAIL_VERSION"
          value = aws_bedrock_guardrail_version.keysai_v1.version
        },
        {
          name  = "TENANTS_TABLE"
          value = aws_dynamodb_table.tenants.name
        },
        {
          name  = "PAYMENTS_TABLE"
          value = aws_dynamodb_table.payments.name
        },
        {
          name  = "MAINTENANCE_TABLE"
          value = aws_dynamodb_table.maintenance.name
        },
        {
          name  = "LEASES_TABLE"
          value = aws_dynamodb_table.leases.name
        },
        {
          name  = "CALL_LOGS_TABLE"
          value = aws_dynamodb_table.call_logs.name
        },
        {
          name  = "VECTOR_DB_HOST"
          value = aws_instance.vector_db.private_ip
        },
        {
          name  = "VECTOR_DB_PORT"
          value = "6333"
        },
        {
          name  = "EMBEDDING_FUNCTION_ARN"
          value = aws_lambda_function.embedding_service.arn
        },
        {
          name  = "RAG_RETRIEVAL_FUNCTION_ARN"
          value = aws_lambda_function.rag_retrieval.arn
        },
        {
          name  = "LOG_LEVEL"
          value = "INFO"
        }
      ]

      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.agent_runtime_container.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "agent"
        }
      }

      healthCheck = {
        command     = ["CMD-SHELL", "curl -f http://localhost:8080/health || exit 1"]
        interval    = 30
        timeout     = 5
        retries     = 3
        startPeriod = 60
      }
    }
  ])

  tags = local.common_tags

  lifecycle {
    ignore_changes = [container_definitions]
  }
}

# Security Group for ECS Tasks
resource "aws_security_group" "ecs_tasks" {
  name        = "${local.prefix}-ecs-tasks-sg"
  description = "Security group for ECS agent runtime tasks"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port   = 8080
    to_port     = 8080
    protocol    = "tcp"
    cidr_blocks = ["10.0.0.0/16"]
    description = "Agent runtime HTTP"
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
    description = "Allow all outbound"
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-ecs-tasks-sg"
  })
}

# ECS Service (with Load Balancer)
# Note: This replaces the previous simple ECS service definition

# Application Load Balancer for Agent Runtime (optional but recommended)
resource "aws_lb" "agent_runtime" {
  name               = "${local.prefix}-agent-alb"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb.id]
  subnets            = [aws_subnet.public.id, aws_subnet.public_b.id]

  enable_deletion_protection = false
  enable_http2               = true

  tags = local.common_tags
}

# Security Group for ALB
resource "aws_security_group" "alb" {
  name        = "${local.prefix}-alb-sg"
  description = "Security group for agent runtime ALB"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
    description = "HTTPS from internet"
  }

  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
    description = "HTTP from internet"
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-alb-sg"
  })
}

# Target Group for Agent Runtime
resource "aws_lb_target_group" "agent_runtime" {
  name        = "${local.prefix}-agent-tg"
  port        = 8080
  protocol    = "HTTP"
  vpc_id      = aws_vpc.main.id
  target_type = "ip"

  health_check {
    enabled             = true
    healthy_threshold   = 2
    interval            = 30
    matcher             = "200"
    path                = "/health"
    port                = "traffic-port"
    protocol            = "HTTP"
    timeout             = 5
    unhealthy_threshold = 3
  }

  deregistration_delay = 30

  tags = local.common_tags
}

# ALB Listener (HTTP - redirect to HTTPS in production)
resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.agent_runtime.arn
  port              = "80"
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.agent_runtime.arn
  }

  tags = local.common_tags
}

# Update ECS Service to use Target Group
resource "aws_ecs_service" "agent_runtime_with_lb" {
  name            = "${local.prefix}-agent-runtime-service-lb"
  cluster         = aws_ecs_cluster.agent_runtime.id
  task_definition = aws_ecs_task_definition.agent_runtime.arn
  desired_count   = 1
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = [aws_subnet.public.id]
    security_groups  = [aws_security_group.ecs_tasks.id]
    assign_public_ip = true
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.agent_runtime.arn
    container_name   = "agent-runtime"
    container_port   = 8080
  }

  depends_on = [aws_lb_listener.http]

  tags = local.common_tags

  lifecycle {
    ignore_changes = [desired_count]
  }
}

# CloudWatch Alarms for ECS
resource "aws_cloudwatch_metric_alarm" "ecs_cpu_high" {
  alarm_name          = "${local.prefix}-ecs-high-cpu"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = "2"
  metric_name         = "CPUUtilization"
  namespace           = "AWS/ECS"
  period              = "300"
  statistic           = "Average"
  threshold           = "80"
  alarm_description   = "Alert when ECS CPU exceeds 80%"
  alarm_actions       = [aws_sns_topic.alerts.arn]

  dimensions = {
    ClusterName = aws_ecs_cluster.agent_runtime.name
    ServiceName = aws_ecs_service.agent_runtime_with_lb.name
  }

  tags = local.common_tags
}

resource "aws_cloudwatch_metric_alarm" "ecs_memory_high" {
  alarm_name          = "${local.prefix}-ecs-high-memory"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = "2"
  metric_name         = "MemoryUtilization"
  namespace           = "AWS/ECS"
  period              = "300"
  statistic           = "Average"
  threshold           = "80"
  alarm_description   = "Alert when ECS memory exceeds 80%"
  alarm_actions       = [aws_sns_topic.alerts.arn]

  dimensions = {
    ClusterName = aws_ecs_cluster.agent_runtime.name
    ServiceName = aws_ecs_service.agent_runtime_with_lb.name
  }

  tags = local.common_tags
}
