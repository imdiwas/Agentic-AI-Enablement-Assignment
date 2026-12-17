# Small VPC for the Qdrant instance and the embedding Lambda.
# No NAT gateway (it would cost more than the whole budget): the embedding Lambda
# only talks to Qdrant on the private network. The EC2 instance gets a public IP
# while running so it can pull the Qdrant image and reach SSM.

data "aws_availability_zones" "available" {
  state = "available"
}

resource "aws_vpc" "main" {
  cidr_block           = "100.20.0.0/16"
  enable_dns_hostnames = true
  enable_dns_support   = true
  tags                 = { Name = "${local.prefix}-vpc" }
}

resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.main.id
  cidr_block              = "100.20.1.0/24"
  availability_zone       = data.aws_availability_zones.available.names[0]
  map_public_ip_on_launch = true
  tags                    = { Name = "${local.prefix}-subnet-a" }
}

resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id
  tags   = { Name = "${local.prefix}-igw" }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main.id
  }

  tags = { Name = "${local.prefix}-public-rt" }
}

resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}

resource "aws_security_group" "embedding_lambda" {
  name        = "${local.prefix}-embedding-lambda-sg"
  description = "Embedding/search Lambda - outbound to Qdrant only"
  vpc_id      = aws_vpc.main.id
  tags        = { Name = "${local.prefix}-embedding-lambda-sg" }
}

resource "aws_vpc_security_group_egress_rule" "embedding_to_qdrant" {
  security_group_id            = aws_security_group.embedding_lambda.id
  referenced_security_group_id = aws_security_group.vector_db.id
  ip_protocol                  = "tcp"
  from_port                    = 6333
  to_port                      = 6333
  description                  = "Qdrant HTTP API"
}

resource "aws_security_group" "vector_db" {
  name        = "${local.prefix}-vector-db-sg"
  description = "Qdrant on EC2 - reachable only from the embedding Lambda"
  vpc_id      = aws_vpc.main.id
  tags        = { Name = "${local.prefix}-vector-db-sg" }
}

resource "aws_vpc_security_group_ingress_rule" "qdrant_from_lambda" {
  security_group_id            = aws_security_group.vector_db.id
  referenced_security_group_id = aws_security_group.embedding_lambda.id
  ip_protocol                  = "tcp"
  from_port                    = 6333
  to_port                      = 6333
  description                  = "Qdrant HTTP API from the embedding Lambda"
}

resource "aws_vpc_security_group_ingress_rule" "ssh_admin" {
  count             = var.ec2_key_name != "" ? 1 : 0
  security_group_id = aws_security_group.vector_db.id
  cidr_ipv4         = var.admin_cidr
  ip_protocol       = "tcp"
  from_port         = 22
  to_port           = 22
  description       = "SSH from the administrator"
}

resource "aws_vpc_security_group_egress_rule" "vector_db_https" {
  security_group_id = aws_security_group.vector_db.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  description       = "Docker Hub, OS packages, SSM"
}

resource "aws_vpc_security_group_egress_rule" "vector_db_http" {
  security_group_id = aws_security_group.vector_db.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "tcp"
  from_port         = 80
  to_port           = 80
  description       = "OS package mirrors"
}
