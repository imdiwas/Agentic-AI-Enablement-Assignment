# EC2 Instance for Qdrant Vector Database

# Latest Amazon Linux 2023 AMI
data "aws_ami" "amazon_linux_2023" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

# User Data Script to Install and Configure Qdrant
locals {
  vector_db_user_data = <<-EOF
    #!/bin/bash
    set -e
    
    # Update system
    yum update -y
    
    # Install Docker
    yum install -y docker
    systemctl start docker
    systemctl enable docker
    usermod -a -G docker ec2-user
    
    # Install Docker Compose
    curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
    chmod +x /usr/local/bin/docker-compose
    
    # Create Qdrant data directory
    mkdir -p /opt/qdrant/storage
    chmod 777 /opt/qdrant/storage
    
    # Create Docker Compose file for Qdrant
    cat > /opt/qdrant/docker-compose.yml <<'COMPOSE'
    version: '3.8'
    services:
      qdrant:
        image: qdrant/qdrant:latest
        container_name: qdrant
        restart: always
        ports:
          - "6333:6333"
          - "6334:6334"
        volumes:
          - /opt/qdrant/storage:/qdrant/storage
        environment:
          - QDRANT__SERVICE__GRPC_PORT=6334
        logging:
          driver: "json-file"
          options:
            max-size: "10m"
            max-file: "3"
    COMPOSE
    
    # Start Qdrant
    cd /opt/qdrant
    /usr/local/bin/docker-compose up -d
    
    # Install CloudWatch agent
    wget https://s3.amazonaws.com/amazoncloudwatch-agent/amazon_linux/amd64/latest/amazon-cloudwatch-agent.rpm
    rpm -U ./amazon-cloudwatch-agent.rpm
    
    # Create CloudWatch config
    cat > /opt/aws/amazon-cloudwatch-agent/etc/config.json <<'CW_CONFIG'
    {
      "metrics": {
        "namespace": "KEYSAI/VectorDB",
        "metrics_collected": {
          "mem": {
            "measurement": [
              {"name": "mem_used_percent", "rename": "MemoryUtilization", "unit": "Percent"}
            ],
            "metrics_collection_interval": 60
          },
          "disk": {
            "measurement": [
              {"name": "used_percent", "rename": "DiskUtilization", "unit": "Percent"}
            ],
            "metrics_collection_interval": 60,
            "resources": ["*"]
          }
        }
      },
      "logs": {
        "logs_collected": {
          "files": {
            "collect_list": [
              {
                "file_path": "/var/log/docker.log",
                "log_group_name": "/aws/ec2/${local.prefix}-vector-db",
                "log_stream_name": "{instance_id}/docker"
              }
            ]
          }
        }
      }
    }
    CW_CONFIG
    
    # Start CloudWatch agent
    /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl \
      -a fetch-config \
      -m ec2 \
      -s \
      -c file:/opt/aws/amazon-cloudwatch-agent/etc/config.json
    
    # Health check script
    cat > /usr/local/bin/qdrant-health-check.sh <<'HEALTH'
    #!/bin/bash
    response=$(curl -s -o /dev/null -w "%%{http_code}" http://localhost:6333/health)
    if [ "$response" = "200" ]; then
      echo "Qdrant is healthy"
      exit 0
    else
      echo "Qdrant is unhealthy (HTTP $response)"
      exit 1
    fi
    HEALTH
    
    chmod +x /usr/local/bin/qdrant-health-check.sh
    
    # Add health check to cron
    echo "*/5 * * * * /usr/local/bin/qdrant-health-check.sh >> /var/log/qdrant-health.log 2>&1" | crontab -
    
    # Signal completion
    echo "Qdrant setup complete" > /var/log/qdrant-setup-complete.log
  EOF
}

# EC2 Key Pair (you should create this manually or import existing)
# This is a placeholder - user needs to create/import a key pair
# Uncomment and configure if needed:
#
# resource "aws_key_pair" "vector_db" {
#   key_name   = "${local.prefix}-vector-db-key"
#   public_key = file("path/to/your/public_key.pub")
#
#   tags = local.common_tags
# }

# EC2 Instance for Qdrant Vector Database
resource "aws_instance" "vector_db" {
  ami                    = data.aws_ami.amazon_linux_2023.id
  instance_type          = "t3.micro"
  subnet_id              = aws_subnet.public.id
  vpc_security_group_ids = [aws_security_group.vector_db.id]
  iam_instance_profile   = aws_iam_instance_profile.vector_db.name
  key_name               = var.ec2_key_name != "" ? var.ec2_key_name : null

  user_data = local.vector_db_user_data

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 20
    delete_on_termination = true
    encrypted             = true

    tags = merge(local.common_tags, {
      Name = "${local.prefix}-vector-db-root-volume"
    })
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  monitoring = true

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-vector-db-ec2"
    Role = "VectorDatabase"
    DB   = "Qdrant"
  })

  lifecycle {
    ignore_changes = [
      ami, # Don't recreate on AMI updates
    ]
  }
}

# Elastic IP for Vector DB (optional but recommended for stability)
resource "aws_eip" "vector_db" {
  domain   = "vpc"
  instance = aws_instance.vector_db.id

  tags = merge(local.common_tags, {
    Name = "${local.prefix}-vector-db-eip"
  })

  depends_on = [aws_internet_gateway.main]
}

# CloudWatch Log Group for EC2 Vector DB
resource "aws_cloudwatch_log_group" "vector_db" {
  name              = "/aws/ec2/${local.prefix}-vector-db"
  retention_in_days = 7

  tags = local.common_tags
}

# CloudWatch Alarm - High CPU on Vector DB
resource "aws_cloudwatch_metric_alarm" "vector_db_cpu" {
  alarm_name          = "${local.prefix}-vector-db-high-cpu"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = "2"
  metric_name         = "CPUUtilization"
  namespace           = "AWS/EC2"
  period              = "300"
  statistic           = "Average"
  threshold           = "80"
  alarm_description   = "Alert when Vector DB CPU exceeds 80%"
  alarm_actions       = [aws_sns_topic.alerts.arn]

  dimensions = {
    InstanceId = aws_instance.vector_db.id
  }

  tags = local.common_tags
}

# CloudWatch Alarm - Instance Status Check Failed
resource "aws_cloudwatch_metric_alarm" "vector_db_status" {
  alarm_name          = "${local.prefix}-vector-db-status-check"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = "2"
  metric_name         = "StatusCheckFailed"
  namespace           = "AWS/EC2"
  period              = "60"
  statistic           = "Maximum"
  threshold           = "0"
  alarm_description   = "Alert when Vector DB instance status check fails"
  alarm_actions       = [aws_sns_topic.alerts.arn]

  dimensions = {
    InstanceId = aws_instance.vector_db.id
  }

  tags = local.common_tags
}
