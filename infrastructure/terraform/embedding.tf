# Layer 4: self-hosted embedding model (BAAI/bge-small-en-v1.5, ONNX) as a Lambda
# container image that you build (layer4-rag/embedding-service). It also serves the
# search_policies tool: embed the question, then hybrid search in Qdrant.

resource "aws_ecr_repository" "embedding" {
  name                 = "${local.prefix_lower}-embedding"
  image_tag_mutability = "IMMUTABLE"
  force_delete         = true

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "embedding" {
  repository = aws_ecr_repository.embedding.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the 3 newest images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 3 }
      action       = { type = "expire" }
    }]
  })
}

resource "aws_iam_role" "embedding" {
  name               = "${local.prefix}-embedding-lambda-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role_policy_attachment" "embedding_vpc" {
  role       = aws_iam_role.embedding.name
  policy_arn = "arn:${local.partition}:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

resource "aws_iam_role_policy_attachment" "embedding_xray" {
  role       = aws_iam_role.embedding.name
  policy_arn = "arn:${local.partition}:iam::aws:policy/AWSXRayDaemonWriteAccess"
}

resource "aws_cloudwatch_log_group" "embedding" {
  name              = "/aws/lambda/${local.prefix}-embedding-search"
  retention_in_days = local.log_retention_days
}

resource "aws_lambda_function" "embedding" {
  function_name = "${local.prefix}-embedding-search"
  description   = "KEYSAI self-hosted embeddings (bge-small-en-v1.5) + search_policies tool"
  role          = aws_iam_role.embedding.arn
  package_type  = "Image"
  image_uri     = "${aws_ecr_repository.embedding.repository_url}:${var.embedding_image_tag}"
  architectures = ["x86_64"]
  timeout       = 30
  memory_size   = 1024

  vpc_config {
    subnet_ids         = [aws_subnet.public.id]
    security_group_ids = [aws_security_group.embedding_lambda.id]
  }

  environment {
    variables = {
      QDRANT_URL        = "http://${aws_instance.vector_db.private_ip}:6333"
      QDRANT_API_KEY    = random_password.qdrant_api_key.result
      QDRANT_COLLECTION = "keystone_policies"
      LOG_LEVEL         = "INFO"
    }
  }

  tracing_config {
    mode = "Active"
  }

  depends_on = [aws_cloudwatch_log_group.embedding, aws_iam_role_policy_attachment.embedding_vpc]
}
