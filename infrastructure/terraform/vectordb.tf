# Layer 4: self-hosted Qdrant on EC2 t3.micro. Stop it when you are not testing:
#   python scripts/env.py stop

data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

resource "random_password" "qdrant_api_key" {
  length  = 40
  special = false
}

data "aws_iam_policy_document" "ec2_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "vector_db" {
  name               = "${local.prefix}-vector-db-role"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume.json
}

resource "aws_iam_role_policy_attachment" "vector_db_ssm" {
  role       = aws_iam_role.vector_db.name
  policy_arn = "arn:${local.partition}:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "vector_db" {
  name = "${local.prefix}-vector-db-profile"
  role = aws_iam_role.vector_db.name
}

resource "aws_instance" "vector_db" {
  ami                    = data.aws_ssm_parameter.al2023.value
  instance_type          = var.vector_db_instance_type
  subnet_id              = aws_subnet.public.id
  vpc_security_group_ids = [aws_security_group.vector_db.id]
  iam_instance_profile   = aws_iam_instance_profile.vector_db.name
  key_name               = var.ec2_key_name != "" ? var.ec2_key_name : null

  user_data = templatefile("${local.repo_root}/layer4-rag/vector-db/user_data.sh.tftpl", {
    qdrant_api_key = random_password.qdrant_api_key.result
    qdrant_version = var.qdrant_version
  })
  user_data_replace_on_change = true

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 8
    encrypted             = true
    delete_on_termination = true
    tags                  = merge(local.tags, { Name = "${local.prefix}-vector-db-root" })
  }

  metadata_options {
    http_endpoint = "enabled"
    http_tokens   = "required"
  }

  credit_specification {
    cpu_credits = "standard" # no surplus-credit charges
  }

  tags = { Name = "${local.prefix}-vector-db" }

  lifecycle {
    ignore_changes = [ami]
  }
}
