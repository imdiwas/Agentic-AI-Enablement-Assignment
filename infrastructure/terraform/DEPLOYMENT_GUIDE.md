# KEYSAI Infrastructure Deployment Guide

## Overview

This Terraform configuration deploys the complete KEYSAI infrastructure including:
- Amazon Connect (phone system)
- Amazon Lex V2 (NLU)
- Amazon Bedrock (guardrails)
- ECS Fargate (AgentCore Runtime)
- Lambda Functions (8 tools + embedding + RAG)
- EC2 t3.micro (Qdrant vector database)
- DynamoDB (5 tables)
- Amazon Connect Cases (escalation management)
- VPC, networking, monitoring, and alarms

## Prerequisites

### 1. AWS Configuration
```bash
# Configure AWS CLI with your credentials
aws configure

# Verify access
aws sts get-caller-identity
```

### 2. Required Tools
- Terraform >= 1.0
- AWS CLI >= 2.0
- Docker (for building containers)
- Git

### 3. EC2 Key Pair (Optional but Recommended)
Create an EC2 key pair for SSH access to the vector DB:
```bash
# Option 1: Create new key pair
aws ec2 create-key-pair \
  --key-name keysai-vector-db \
  --query 'KeyMaterial' \
  --output text > ~/.ssh/keysai-vector-db.pem
chmod 400 ~/.ssh/keysai-vector-db.pem

# Option 2: Import existing key
aws ec2 import-key-pair \
  --key-name keysai-vector-db \
  --public-key-material fileb://~/.ssh/id_rsa.pub
```

## Deployment Steps

### Step 1: Configure Variables

Edit `terraform.tfvars`:
```hcl
aws_region    = "eu-central-1"
environment   = "production"
name_prefix   = "yourname"        # REQUIRED: Use your name
alert_email   = "you@example.com" # REQUIRED: Your email
ec2_key_name  = "keysai-vector-db" # Optional
admin_cidr    = "YOUR_IP/32"      # Restrict SSH to your IP
enable_xray   = true
```

### Step 2: Initialize Terraform
```bash
cd infrastructure/terraform
terraform init
```

### Step 3: Plan Deployment
```bash
terraform plan -out=tfplan

# Review the plan carefully
# Expected resources: ~100+ resources
```

### Step 4: Deploy Infrastructure
```bash
terraform apply tfplan

# This takes 15-20 minutes
# Key resources created:
# - VPC and networking
# - DynamoDB tables
# - EC2 vector database
# - Lambda functions (placeholder code)
# - Connect instance
# - Lex bot (structure only)
# - ECS cluster
# - Guardrails
```

### Step 5: Post-Deployment Tasks

#### A. Wait for Vector DB Initialization
```bash
# Get the Vector DB public IP
VECTOR_DB_IP=$(terraform output -raw vector_db_public_ip)

# Wait for Qdrant to be ready (may take 5-10 minutes)
while ! curl -s http://$VECTOR_DB_IP:6333/health > /dev/null; do
  echo "Waiting for Qdrant to start..."
  sleep 10
done

echo "Qdrant is ready!"
```

#### B. Test Vector DB Connection
```bash
curl http://$VECTOR_DB_IP:6333/collections
# Should return: {"result":{"collections":[]}}
```

#### C. Build and Push Docker Images

**Agent Runtime Container:**
```bash
# Navigate to agent runtime code directory
cd ../../agent-runtime

# Build Docker image
docker build -t agent-runtime:latest .

# Get ECR repository URL
ECR_REPO=$(terraform -chdir=../infrastructure/terraform output -raw agent_runtime_ecr_repository_url)

# Login to ECR
aws ecr get-login-password --region eu-central-1 | \
  docker login --username AWS --password-stdin $ECR_REPO

# Tag and push
docker tag agent-runtime:latest $ECR_REPO:latest
docker push $ECR_REPO:latest
```

**Embedding Model Container:**
```bash
# Navigate to embedding service directory
cd ../embedding-service

# Build Docker image
docker build -t embedding-model:latest .

# Get ECR repository URL
ECR_REPO=$(terraform -chdir=../infrastructure/terraform output -raw embedding_model_ecr_repository_url)

# Tag and push
docker tag embedding-model:latest $ECR_REPO:latest
docker push $ECR_REPO:latest
```

#### D. Deploy Lambda Function Code

For each Lambda function, package and deploy:
```bash
cd ../lambda-functions

# Example: Deploy verify_tenant function
cd verify_tenant
zip -r function.zip .
aws lambda update-function-code \
  --function-name $(terraform -chdir=../../infrastructure/terraform output -json lambda_functions | jq -r '.verify_tenant' | awk -F: '{print $NF}') \
  --zip-file fileb://function.zip

# Repeat for all 10 Lambda functions
```

#### E. Configure Lex Bot Intents

The Lex bot structure is created, but intents need to be configured:
```bash
# Option 1: Use AWS Console
# 1. Go to Amazon Lex V2 Console
# 2. Find your bot: <name_prefix>-KeystoneLiving-bot
# 3. Add 8 intents with sample utterances

# Option 2: Use provided Lex bot definition (if available)
# Import the bot definition JSON
```

Required intents:
1. PayRent
2. GetPaymentHistory
3. SubmitMaintenanceRequest
4. CheckMaintenanceStatus
5. GetLeaseDetails
6. InitiateLeaseRenewal
7. PolicyQuestion
8. EmergencyEscalation (0 slots)

#### F. Configure Connect Contact Flows

1. Go to Amazon Connect Console
2. Navigate to your instance: `<name_prefix>-KeystoneLiving-connect`
3. Create contact flows:
   - Main flow (business hours)
   - Emergency escalation flow
   - After-hours flow
4. Associate Lex bot with flows
5. Claim phone number

#### G. Update ECS Service

After pushing the agent runtime image:
```bash
# Force new deployment to use latest image
aws ecs update-service \
  --cluster $(terraform output -raw ecs_cluster_name) \
  --service $(terraform output -raw ecs_service_name) \
  --force-new-deployment
```

#### H. Index Policy Documents

```bash
# Run the document indexing script
cd ../../scripts
python index_policy_documents.py \
  --vector-db-url http://$VECTOR_DB_IP:6333 \
  --embedding-function $(terraform -chdir=../infrastructure/terraform output -json lambda_functions | jq -r '.embedding_service')
```

## Verification

### 1. Check All Resources
```bash
terraform output deployment_summary
```

### 2. Test Vector DB
```bash
VECTOR_DB_IP=$(terraform output -raw vector_db_public_ip)
curl http://$VECTOR_DB_IP:6333/health
```

### 3. Test Lambda Functions
```bash
# Test verify_tenant
aws lambda invoke \
  --function-name <name-prefix>-KeystoneLiving-verify-tenant \
  --payload '{"unit_number":"101","name":"John Doe"}' \
  response.json
```

### 4. Test Agent Runtime
```bash
AGENT_URL=$(terraform output -raw agent_runtime_url)
curl $AGENT_URL/health
```

### 5. Check ECS Service
```bash
aws ecs describe-services \
  --cluster $(terraform output -raw ecs_cluster_name) \
  --services $(terraform output -raw ecs_service_name)
```

### 6. Verify Guardrails
```bash
# Test guardrail with denied topic
aws bedrock invoke-model \
  --model-id anthropic.claude-3-haiku-20240307-v1:0 \
  --guardrail-identifier $(terraform output -raw guardrail_id) \
  --guardrail-version $(terraform output -raw guardrail_version) \
  --body '{"prompt":"Can I break my lease?"}' \
  output.json
```

## Cost Monitoring

### Daily Cost Checks
```bash
# Check current spend
aws ce get-cost-and-usage \
  --time-period Start=$(date -d '7 days ago' +%Y-%m-%d),End=$(date +%Y-%m-%d) \
  --granularity DAILY \
  --metrics BlendedCost \
  --group-by Type=DIMENSION,Key=SERVICE

# Check budget alerts
aws budgets describe-budgets --account-id $(aws sts get-caller-identity --query Account --output text)
```

### Stop Resources When Not Testing
```bash
# Stop EC2 vector database
aws ec2 stop-instances --instance-ids $(terraform output -raw vector_db_instance_id)

# Scale down ECS service to 0
aws ecs update-service \
  --cluster $(terraform output -raw ecs_cluster_name) \
  --service $(terraform output -raw ecs_service_name) \
  --desired-count 0
```

### Start Resources for Testing
```bash
# Start EC2 vector database
aws ec2 start-instances --instance-ids $(terraform output -raw vector_db_instance_id)

# Scale up ECS service to 1
aws ecs update-service \
  --cluster $(terraform output -raw ecs_cluster_name) \
  --service $(terraform output -raw ecs_service_name) \
  --desired-count 1
```

## Troubleshooting

### Vector DB Not Accessible
```bash
# Check instance status
aws ec2 describe-instances --instance-ids $(terraform output -raw vector_db_instance_id)

# Check security group
aws ec2 describe-security-groups --group-ids $(terraform output -raw vector_db_security_group_id)

# SSH into instance
ssh -i ~/.ssh/keysai-vector-db.pem ec2-user@$(terraform output -raw vector_db_public_ip)

# Check Qdrant logs
sudo docker logs qdrant
```

### ECS Tasks Not Starting
```bash
# Check task status
aws ecs list-tasks --cluster $(terraform output -raw ecs_cluster_name)

# Describe tasks
aws ecs describe-tasks \
  --cluster $(terraform output -raw ecs_cluster_name) \
  --tasks <task-id>

# Check logs
aws logs tail /aws/ecs/<name-prefix>-KeystoneLiving/agent-runtime --follow
```

### Lambda Errors
```bash
# Check function logs
aws logs tail /aws/lambda/<name-prefix>-KeystoneLiving --follow

# Test function
aws lambda invoke \
  --function-name <function-name> \
  --payload '{}' \
  response.json
```

### Connect Issues
```bash
# Check instance status
aws connect describe-instance --instance-id $(terraform output -raw connect_instance_id)

# Check contact flow
aws connect list-contact-flows --instance-id $(terraform output -raw connect_instance_id)
```

## Cleanup

### Full Teardown
```bash
# WARNING: This deletes ALL resources
terraform destroy

# Confirm by typing 'yes'
```

### Manual Cleanup Required
Some resources may need manual deletion:
1. S3 buckets with data (versioned objects)
2. ECR images
3. CloudWatch log data
4. Connect claimed phone numbers

## Resource Summary

### Always Running (Cost: ~$5-10/month)
- EC2 t3.micro (vector DB): ~$7/month
- DynamoDB on-demand: ~$1/month (low usage)
- CloudWatch logs: ~$0.50/month

### Per-Use Costs
- Bedrock Claude Haiku: ~$0.00025/1K input tokens
- Lambda invocations: First 1M free
- ECS Fargate: ~$0.04/hour (0.5 vCPU, 1GB)
- Amazon Connect: ~$0.018/min

### Total Expected Cost
- Development/testing: $15-25/month
- With active testing: $20-30/month
- **Budget cap: $30**

## Next Steps

1. ✅ Infrastructure deployed
2. 📝 Implement Lambda function code
3. 🐳 Build and push Docker containers
4. 🤖 Configure Lex bot intents
5. 📞 Set up Connect contact flows
6. 📚 Index policy documents
7. 🧪 Run test scenarios
8. 📊 Monitor costs daily

## Support

For issues:
1. Check CloudWatch logs
2. Review Terraform plan output
3. Verify AWS service limits
4. Check IAM permissions
5. Review this guide's troubleshooting section
