# ECR Repositories for Docker Containers

# ECR Repository for AgentCore Runtime Container
resource "aws_ecr_repository" "agent_runtime" {
  name                 = "${local.prefix}-agent-runtime"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }

  encryption_configuration {
    encryption_type = "AES256"
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-agent-runtime-ecr"
  })
}

# ECR Lifecycle Policy for Agent Runtime
resource "aws_ecr_lifecycle_policy" "agent_runtime" {
  repository = aws_ecr_repository.agent_runtime.name

  policy = jsonencode({
    rules = [
      {
        rulePriority = 1
        description  = "Keep last 5 images"
        selection = {
          tagStatus   = "any"
          countType   = "imageCountMoreThan"
          countNumber = 5
        }
        action = {
          type = "expire"
        }
      }
    ]
  })
}

# ECR Repository for Embedding Model Lambda Container
resource "aws_ecr_repository" "embedding_model" {
  name                 = "${local.prefix}-embedding-model"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }

  encryption_configuration {
    encryption_type = "AES256"
  }

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-embedding-model-ecr"
  })
}

# ECR Lifecycle Policy for Embedding Model
resource "aws_ecr_lifecycle_policy" "embedding_model" {
  repository = aws_ecr_repository.embedding_model.name

  policy = jsonencode({
    rules = [
      {
        rulePriority = 1
        description  = "Keep last 3 images"
        selection = {
          tagStatus   = "any"
          countType   = "imageCountMoreThan"
          countNumber = 3
        }
        action = {
          type = "expire"
        }
      }
    ]
  })
}
