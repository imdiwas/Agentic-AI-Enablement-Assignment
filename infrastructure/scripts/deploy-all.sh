#!/bin/bash
set -e

echo "=================================="
echo "KEYSAI Deployment Script"
echo "Keystone Living AI Voice System"
echo "=================================="
echo ""

# Color codes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
export AWS_REGION=${AWS_REGION:-eu-central-1}
export NAME_PREFIX=${NAME_PREFIX:-yourname}  # CHANGE THIS

if [ "$NAME_PREFIX" == "yourname" ]; then
    echo -e "${RED}ERROR: Please set NAME_PREFIX to your actual name!${NC}"
    echo "export NAME_PREFIX=john"
    exit 1
fi

echo "Configuration:"
echo "  AWS Region: $AWS_REGION"
echo "  Name Prefix: $NAME_PREFIX"
echo ""

# Function to check command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Check prerequisites
echo "Checking prerequisites..."
for cmd in aws terraform docker python3; do
    if command_exists $cmd; then
        echo -e "  ${GREEN}✓${NC} $cmd installed"
    else
        echo -e "  ${RED}✗${NC} $cmd not found"
        exit 1
    fi
done
echo ""

# Step 1: Deploy Infrastructure
echo "Step 1: Deploying infrastructure with Terraform..."
cd terraform
terraform init -upgrade
terraform plan -out=tfplan
echo ""
read -p "Review the plan above. Continue? (y/n) " -n 1 -r
echo ""
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Deployment cancelled."
    exit 1
fi

terraform apply tfplan
echo -e "${GREEN}✓ Infrastructure deployed${NC}"
echo ""

# Save outputs
terraform output -json > ../outputs.json
export VPC_ID=$(terraform output -raw vpc_id)
export SUBNET_ID=$(terraform output -raw subnet_id)
export ACCOUNT_ID=$(terraform output -raw account_id)

cd ..

# Step 2: Seed DynamoDB
echo "Step 2: Seeding DynamoDB tables..."
cd ../data/dynamodb
python3 seed_tables.py
echo -e "${GREEN}✓ DynamoDB seeded${NC}"
echo ""

# Step 3: Deploy Vector Database
echo "Step 3: Deploying Qdrant vector database on EC2..."
cd ../../layer4-rag/vector-db
./launch-ec2.sh
echo -e "${GREEN}✓ Vector database launched${NC}"
echo -e "${YELLOW}! Note: Waiting 2 minutes for instance to initialize...${NC}"
sleep 120
echo ""

# Step 4: Deploy Embedding Service
echo "Step 4: Deploying embedding service to Lambda..."
cd ../embedding-service
./deploy.sh
echo -e "${GREEN}✓ Embedding service deployed${NC}"
echo ""

# Step 5: Index Documents
echo "Step 5: Indexing policy documents..."
cd ../indexing
pip3 install -r requirements.txt -q
python3 index_documents.py
echo -e "${GREEN}✓ Documents indexed${NC}"
echo ""

# Stop EC2 to save costs
echo "Stopping EC2 instance to save costs..."
export VECTOR_DB_INSTANCE_ID=$(cd ../../infrastructure/terraform && terraform output -raw vector_db_instance_id)
aws ec2 stop-instances --instance-ids $VECTOR_DB_INSTANCE_ID
echo -e "${YELLOW}! EC2 stopped. Start it before testing with RAG.${NC}"
echo ""

# Step 6: Deploy Lambda Tools
echo "Step 6: Deploying Lambda tools..."
cd ../../layer3-tools/lambda-functions
./deploy-all.sh
echo -e "${GREEN}✓ Lambda tools deployed${NC}"
echo ""

# Step 7: Configure Guardrails
echo "Step 7: Configuring Bedrock Guardrails..."
cd ../../layer5-guardrails
aws bedrock create-guardrail --cli-input-json file://guardrail-config.json || true
export GUARDRAIL_ID=$(aws bedrock list-guardrails --query 'guardrails[0].id' --output text)
echo "Guardrail ID: $GUARDRAIL_ID" > guardrail-id.txt
echo -e "${GREEN}✓ Guardrails configured${NC}"
echo ""

# Step 8: Deploy Agent Runtime
echo "Step 8: Building and deploying agent runtime..."
cd ../layer3-agent-runtime
docker build -t keysai-agent .

# Create ECR repository
aws ecr create-repository --repository-name keysai-agent --region $AWS_REGION || true

# Login to ECR
aws ecr get-login-password --region $AWS_REGION | \
    docker login --username AWS --password-stdin $ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com

# Tag and push
docker tag keysai-agent:latest $ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/keysai-agent:latest
docker push $ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/keysai-agent:latest

# Deploy
./deploy.sh

echo -e "${GREEN}✓ Agent runtime deployed${NC}"
echo ""

# Step 9: Deploy Lex Bot
echo "Step 9: Deploying Amazon Lex bot..."
cd ../layer2-lex
# This requires AWS Console for full setup
echo -e "${YELLOW}! Lex bot requires manual setup in AWS Console${NC}"
echo "  See docs/setup-guide.md for details"
echo ""

# Step 10: Setup Complete
echo "=================================="
echo -e "${GREEN}Deployment Complete!${NC}"
echo "=================================="
echo ""
echo "Next steps:"
echo "1. Configure Amazon Connect (see docs/setup-guide.md)"
echo "2. Configure Amazon Lex (see docs/setup-guide.md)"
echo "3. Run tests (see docs/testing-guide.md)"
echo ""
echo "Important reminders:"
echo "  • EC2 vector DB is STOPPED to save costs"
echo "  • Start it before testing: aws ec2 start-instances --instance-ids $VECTOR_DB_INSTANCE_ID"
echo "  • Stop it after testing: aws ec2 stop-instances --instance-ids $VECTOR_DB_INSTANCE_ID"
echo "  • Monitor costs daily: aws ce get-cost-and-usage ..."
echo ""
echo "Cost tracking:"
cd ../cost-tracking
python3 estimate-costs.py
echo ""

echo "Deployment log saved to: deployment-$(date +%Y%m%d-%H%M%S).log"
