# KEYSAI Setup Guide

Complete step-by-step guide to deploy the Keystone Living Agentic AI Voice System.

## Prerequisites

### Required Tools
- AWS CLI v2 configured with credentials
- Terraform >= 1.0
- Docker and Docker Compose
- Python 3.11+
- Node.js 18+ (for some deployment scripts)
- Git

### AWS Account Requirements
- Appropriate IAM permissions for:
  - Amazon Connect
  - Amazon Lex V2
  - Amazon Bedrock
  - Lambda
  - DynamoDB
  - EC2
  - VPC
  - CloudWatch
  - SNS
  - Budgets

### Budget Setup
Before starting, set up billing alerts:
```bash
aws budgets create-budget \
  --account-id YOUR_ACCOUNT_ID \
  --budget file://budget-config.json
```

## Step 1: Configure Variables

### 1.1 Update Terraform Variables

Edit `infrastructure/terraform/variables.tf`:

```bash
cd infrastructure/terraform
cp terraform.tfvars.example terraform.tfvars
nano terraform.tfvars
```

Set these values:
```hcl
name_prefix  = "yourname"              # USE YOUR NAME
alert_email  = "your@email.com"
aws_region   = "eu-central-1"
admin_cidr   = "YOUR_IP/32"            # Your IP for SSH access
```

### 1.2 Create EC2 Key Pair

```bash
aws ec2 create-key-pair \
  --key-name yourname-KeystoneLiving-key \
  --query 'KeyMaterial' \
  --output text > ~/.ssh/keystone-key.pem

chmod 400 ~/.ssh/keystone-key.pem
```

## Step 2: Deploy Infrastructure

### 2.1 Initialize Terraform

```bash
cd infrastructure/terraform
terraform init
```

### 2.2 Review Plan

```bash
terraform plan -out=tfplan
```

Review the resources to be created. Expected resources:
- 1 VPC
- 1 Subnet
- 1 Internet Gateway
- 5 DynamoDB tables
- Security groups
- CloudWatch log groups
- SNS topic
- Budget alerts

### 2.3 Apply Infrastructure

```bash
terraform apply tfplan
```

**Expected Cost**: ~$0.50/day for DynamoDB + EC2 (when running)

### 2.4 Note Output Values

```bash
terraform output > ../outputs.txt
```

Save these values for later steps.

## Step 3: Seed DynamoDB Tables

### 3.1 Install AWS CLI Helper

```bash
pip install boto3
```

### 3.2 Load Seed Data

```bash
cd ../../data/dynamodb
python seed_tables.py
```

This creates test tenant data for:
- John Smith (unit 305)
- Sarah Johnson (unit 101)
- Michael Brown (unit 202)
- Emily Davis (unit 410)
- David Wilson (unit 508)

## Step 4: Deploy Vector Database (Qdrant)

### 4.1 Launch EC2 Instance

```bash
cd ../../layer4-rag/vector-db
./launch-ec2.sh
```

This creates a t3.micro instance with Qdrant.

### 4.2 Verify Qdrant Running

```bash
export QDRANT_URL=$(terraform output -raw vector_db_public_ip)
curl http://${QDRANT_URL}:6333/health
```

Expected response: `{"status":"ok"}`

**IMPORTANT**: Stop the instance when not testing:
```bash
aws ec2 stop-instances --instance-ids $(terraform output -raw vector_db_instance_id)
```

## Step 5: Deploy Embedding Service (Lambda)

### 5.1 Build Docker Image

```bash
cd ../embedding-service
docker build -t keysai-embeddings .
```

### 5.2 Push to ECR

```bash
aws ecr create-repository --repository-name keysai-embeddings

aws ecr get-login-password --region eu-central-1 | \
  docker login --username AWS --password-stdin YOUR_ACCOUNT_ID.dkr.ecr.eu-central-1.amazonaws.com

docker tag keysai-embeddings:latest YOUR_ACCOUNT_ID.dkr.ecr.eu-central-1.amazonaws.com/keysai-embeddings:latest

docker push YOUR_ACCOUNT_ID.dkr.ecr.eu-central-1.amazonaws.com/keysai-embeddings:latest
```

### 5.3 Deploy Lambda Function

```bash
./deploy.sh
```

## Step 6: Index Policy Documents

### 6.1 Start Qdrant (if stopped)

```bash
aws ec2 start-instances --instance-ids $(terraform output -raw vector_db_instance_id)
# Wait 2 minutes for startup
```

### 6.2 Run Indexing Script

```bash
cd ../indexing
pip install -r requirements.txt
python index_documents.py
```

Expected output:
```
Indexed: lease_terms_and_conditions.md (12 chunks)
Indexed: rent_payment_options_and_late_fees.md (8 chunks)
Indexed: maintenance_slas_and_process.md (10 chunks)
Indexed: community_rules_and_policies.md (15 chunks)
Indexed: move_out_checklist_and_deposit.md (9 chunks)
Indexed: emergency_maintenance_procedures.md (14 chunks)
Total: 68 chunks indexed
```

### 6.3 Test Retrieval

```bash
python test_retrieval.py "What is the late fee policy?"
```

Should return relevant chunk from rent_payment_options document.

### 6.4 Stop Qdrant

```bash
aws ec2 stop-instances --instance-ids $(terraform output -raw vector_db_instance_id)
```

## Step 7: Deploy Lambda Tools

### 7.1 Package and Deploy All Tools

```bash
cd ../../../layer3-tools/lambda-functions
./deploy-all.sh
```

This deploys 8 Lambda functions:
- verify_tenant
- process_rent_payment
- get_payment_history
- submit_maintenance_request
- check_maintenance_status
- get_lease_details
- initiate_lease_renewal
- log_call_outcome

### 7.2 Test a Tool

```bash
aws lambda invoke \
  --function-name yourname-KeystoneLiving-verify-tenant \
  --payload '{"unit_number":"305","full_name":"john smith"}' \
  response.json

cat response.json
```

Expected: `{"verified": true, "tenant_id": "TNT-001", ...}`

## Step 8: Configure Bedrock Guardrails

### 8.1 Create Guardrail

```bash
cd ../../layer5-guardrails
aws bedrock create-guardrail --cli-input-json file://guardrail-config.json
```

### 8.2 Note Guardrail ID

```bash
export GUARDRAIL_ID=$(aws bedrock list-guardrails --query 'guardrails[0].id' --output text)
echo $GUARDRAIL_ID > guardrail-id.txt
```

## Step 9: Configure MCP Gateway

### 9.1 Create AgentCore Gateway

```bash
cd ../layer3-tools/mcp-gateway
./setup-gateway.sh
```

### 9.2 Register Lambda Tools

```bash
./register-tools.sh
```

## Step 10: Build and Deploy Agent Runtime

### 10.1 Build Docker Image

```bash
cd ../../layer3-agent-runtime
docker build -t keysai-agent .
```

### 10.2 Push to ECR

```bash
aws ecr create-repository --repository-name keysai-agent

docker tag keysai-agent:latest YOUR_ACCOUNT_ID.dkr.ecr.eu-central-1.amazonaws.com/keysai-agent:latest

docker push YOUR_ACCOUNT_ID.dkr.ecr.eu-central-1.amazonaws.com/keysai-agent:latest
```

### 10.3 Deploy to AgentCore Runtime

```bash
./deploy.sh
```

### 10.4 Test Agent Endpoint

```bash
curl -X POST https://YOUR_AGENTCORE_ENDPOINT/invoke \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "test-123",
    "input_text": "Hello",
    "session_attributes": {}
  }'
```

## Step 11: Configure Amazon Lex V2

### 11.1 Create Lex Bot

```bash
cd ../../layer2-lex
aws lexv2-models create-bot --cli-input-json file://bot-definition.json
```

### 11.2 Create Intents

```bash
for intent in intents/*.json; do
  aws lexv2-models create-intent \
    --bot-id YOUR_BOT_ID \
    --bot-version DRAFT \
    --locale-id en_US \
    --cli-input-json file://$intent
done
```

### 11.3 Build Bot

```bash
aws lexv2-models build-bot-locale \
  --bot-id YOUR_BOT_ID \
  --bot-version DRAFT \
  --locale-id en_US
```

### 11.4 Create Alias

```bash
aws lexv2-models create-bot-alias \
  --bot-id YOUR_BOT_ID \
  --bot-alias-name PROD \
  --bot-version DRAFT
```

## Step 12: Configure Amazon Connect

### 12.1 Create Connect Instance

Via AWS Console (cannot be done via CLI easily):
1. Navigate to Amazon Connect
2. Create instance: `yourname-KeystoneLiving`
3. Note the instance ARN

### 12.2 Claim Phone Number

```bash
aws connect claim-phone-number \
  --target-arn YOUR_INSTANCE_ARN \
  --phone-number-country-code US \
  --phone-number-type DID
```

### 12.3 Create Business Hours

```bash
cd ../../layer1-connect
aws connect create-hours-of-operation \
  --instance-id YOUR_INSTANCE_ID \
  --cli-input-json file://business-hours.json
```

### 12.4 Create Queues

```bash
aws connect create-queue \
  --instance-id YOUR_INSTANCE_ID \
  --cli-input-json file://queue-config.json
```

### 12.5 Import Contact Flows

Via AWS Console:
1. Navigate to Routing → Contact Flows
2. Create new flow
3. Import `main-contact-flow.json`
4. Update placeholders (Lex bot ARN, queue ARNs)
5. Publish

### 12.6 Associate Lex Bot

```bash
aws connect associate-bot \
  --instance-id YOUR_INSTANCE_ID \
  --lex-v2-bot BotId=YOUR_BOT_ID,AliasArn=YOUR_ALIAS_ARN
```

### 12.7 Set Phone Number to Contact Flow

Via AWS Console:
1. Phone Numbers
2. Select your claimed number
3. Associate to main contact flow

## Step 13: Configure Connect Cases

### 13.1 Enable Cases

Via AWS Console:
1. Navigate to Cases in Connect
2. Enable Cases
3. Create domains

### 13.2 Create Case Templates

```bash
cd ../layer5-guardrails/connect-cases
aws connectcases create-template --cli-input-json file://case-templates.json
```

## Step 14: Configure Observability

### 14.1 Enable X-Ray

```bash
cd ../../layer6-observability/xray
./enable-xray.sh
```

### 14.2 Create CloudWatch Dashboard

```bash
cd ../cloudwatch
aws cloudwatch put-dashboard --cli-input-json file://dashboards.json
```

### 14.3 Verify Alarms

```bash
aws cloudwatch describe-alarms --alarm-names yourname-KeystoneLiving-high-error-rate
```

## Step 15: Final Verification

### 15.1 Check All Services

```bash
cd ../../../infrastructure/scripts
./check-services.sh
```

Expected output:
```
✓ DynamoDB tables: 5/5 active
✓ Lambda functions: 8/8 available
✓ Lex bot: BUILT
✓ Connect instance: ACTIVE
✓ Agent runtime: HEALTHY
✓ Guardrails: ACTIVE
```

### 15.2 Test Call Flow

1. Dial your Connect phone number
2. Verify greeting plays
3. Test a simple request
4. Check CloudWatch logs

## Cost Management

### Daily Checks

```bash
# Check current spend
aws ce get-cost-and-usage \
  --time-period Start=2024-01-01,End=2024-01-31 \
  --granularity DAILY \
  --metrics BlendedCost

# Check budget status
aws budgets describe-budget \
  --account-id YOUR_ACCOUNT_ID \
  --budget-name yourname-KeystoneLiving-budget
```

### Stop Services When Not Testing

```bash
# Stop EC2
aws ec2 stop-instances --instance-ids $(terraform output -raw vector_db_instance_id)

# Disable Connect (via console if needed to save costs)
```

### Monitor Costs

Dashboard URL: https://console.aws.amazon.com/cost-management/home#/dashboard

## Troubleshooting

See [troubleshooting.md](./troubleshooting.md) for common issues and solutions.

## Next Steps

1. Run evaluation tests: [testing-guide.md](./testing-guide.md)
2. Monitor costs: [cost-management.md](./cost-management.md)
3. Review test results
4. Document failures and fixes

## Support

- AWS Documentation: https://docs.aws.amazon.com/
- Bedrock AgentCore: https://docs.aws.amazon.com/bedrock/
- Amazon Connect: https://docs.aws.amazon.com/connect/

---

**Remember**: Stop EC2 when not actively testing to stay under budget!
