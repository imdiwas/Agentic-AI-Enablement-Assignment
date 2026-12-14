#!/bin/bash
set -e

echo "=================================="
echo "KEYSAI Terraform Deployment"
echo "=================================="
echo ""

# Color codes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Check if terraform is installed
if ! command -v terraform &> /dev/null; then
    echo -e "${RED}Error: Terraform is not installed${NC}"
    echo "Install from: https://www.terraform.io/downloads"
    exit 1
fi

# Check if AWS CLI is installed
if ! command -v aws &> /dev/null; then
    echo -e "${RED}Error: AWS CLI is not installed${NC}"
    echo "Install from: https://aws.amazon.com/cli/"
    exit 1
fi

# Check AWS credentials
echo "Checking AWS credentials..."
if ! aws sts get-caller-identity &> /dev/null; then
    echo -e "${RED}Error: AWS credentials not configured${NC}"
    echo "Run: aws configure"
    exit 1
fi

ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
echo -e "${GREEN}✓ AWS Account ID: $ACCOUNT_ID${NC}"
echo ""

# Check if terraform.tfvars exists
if [ ! -f "terraform.tfvars" ]; then
    echo -e "${RED}Error: terraform.tfvars not found${NC}"
    echo "Please create terraform.tfvars with your configuration"
    exit 1
fi

# Read name_prefix from terraform.tfvars
NAME_PREFIX=$(grep "name_prefix" terraform.tfvars | cut -d'"' -f2)
if [ "$NAME_PREFIX" == "yourname" ]; then
    echo -e "${RED}Error: Please update name_prefix in terraform.tfvars${NC}"
    echo "Change 'yourname' to your actual name"
    exit 1
fi

echo -e "${BLUE}Configuration:${NC}"
echo "  Name Prefix: $NAME_PREFIX"
echo "  Account ID: $ACCOUNT_ID"
echo ""

# Step 1: Initialize Terraform
echo -e "${BLUE}Step 1: Initializing Terraform...${NC}"
terraform init -upgrade
echo -e "${GREEN}✓ Terraform initialized${NC}"
echo ""

# Step 2: Validate configuration
echo -e "${BLUE}Step 2: Validating Terraform configuration...${NC}"
terraform validate
echo -e "${GREEN}✓ Configuration valid${NC}"
echo ""

# Step 3: Format check
echo -e "${BLUE}Step 3: Checking Terraform formatting...${NC}"
terraform fmt -check || terraform fmt
echo -e "${GREEN}✓ Formatting checked${NC}"
echo ""

# Step 4: Plan
echo -e "${BLUE}Step 4: Creating Terraform plan...${NC}"
terraform plan -out=tfplan
echo -e "${GREEN}✓ Plan created${NC}"
echo ""

# Show what will be created
echo -e "${YELLOW}Resources to be created:${NC}"
terraform show -json tfplan | grep -o '"type":"[^"]*"' | sort | uniq -c || true
echo ""

# Confirm deployment
echo -e "${YELLOW}===========================================${NC}"
echo -e "${YELLOW}Review the plan above carefully!${NC}"
echo -e "${YELLOW}===========================================${NC}"
echo ""
echo "This will create:"
echo "  • 1 VPC with subnet and internet gateway"
echo "  • 5 DynamoDB tables (Tenants, Payments, Maintenance, Leases, CallLogs)"
echo "  • Security groups for EC2 vector database"
echo "  • CloudWatch log groups"
echo "  • SNS topic for alerts"
echo "  • Budget with cost alerts"
echo "  • CloudWatch alarms"
echo ""
echo -e "${YELLOW}Estimated initial cost: ~$0.50/day (with EC2 stopped)${NC}"
echo ""

read -p "Do you want to proceed with deployment? (yes/no): " -r
echo ""
if [[ ! $REPLY =~ ^[Yy][Ee][Ss]$ ]]; then
    echo "Deployment cancelled."
    exit 0
fi

# Step 5: Apply
echo -e "${BLUE}Step 5: Applying Terraform configuration...${NC}"
terraform apply tfplan
echo -e "${GREEN}✓ Infrastructure deployed!${NC}"
echo ""

# Step 6: Save outputs
echo -e "${BLUE}Step 6: Saving outputs...${NC}"
terraform output -json > outputs.json
terraform output > outputs.txt

echo -e "${GREEN}✓ Outputs saved to outputs.json and outputs.txt${NC}"
echo ""

# Display important outputs
echo -e "${BLUE}===========================================${NC}"
echo -e "${BLUE}Deployment Complete!${NC}"
echo -e "${BLUE}===========================================${NC}"
echo ""
echo -e "${GREEN}Important Information:${NC}"
echo ""

echo "VPC ID: $(terraform output -raw vpc_id 2>/dev/null || echo 'N/A')"
echo "Subnet ID: $(terraform output -raw subnet_id 2>/dev/null || echo 'N/A')"
echo "Account ID: $(terraform output -raw account_id 2>/dev/null || echo $ACCOUNT_ID)"
echo "Region: $(terraform output -raw region 2>/dev/null || echo 'N/A')"
echo ""

echo -e "${YELLOW}DynamoDB Tables Created:${NC}"
echo "  • $(terraform output -raw tenants_table_name 2>/dev/null || echo 'N/A')"
echo "  • $(terraform output -raw payments_table_name 2>/dev/null || echo 'N/A')"
echo "  • $(terraform output -raw maintenance_table_name 2>/dev/null || echo 'N/A')"
echo "  • $(terraform output -raw leases_table_name 2>/dev/null || echo 'N/A')"
echo "  • $(terraform output -raw call_logs_table_name 2>/dev/null || echo 'N/A')"
echo ""

echo -e "${GREEN}Next Steps:${NC}"
echo "1. Seed DynamoDB tables: cd ../../data/dynamodb && python seed_tables.py"
echo "2. Deploy Lambda tools: cd ../../layer3-tools/lambda-functions && ./deploy-all.sh"
echo "3. Deploy vector database: cd ../../layer4-rag/vector-db && ./launch-ec2.sh"
echo "4. Continue with setup-guide.md for remaining steps"
echo ""

echo -e "${YELLOW}Cost Management:${NC}"
echo "• Monitor daily: aws ce get-cost-and-usage ..."
echo "• Budget alerts configured at \$20 and \$28"
echo "• Check your email for alert confirmation"
echo ""

echo -e "${GREEN}Deployment log saved!${NC}"
echo "Outputs: outputs.json, outputs.txt"
echo ""
