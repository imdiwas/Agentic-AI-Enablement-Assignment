# Terraform Infrastructure Deployment

## Quick Start

### Prerequisites
1. **Terraform** installed (>= 1.0)
   - Download: https://www.terraform.io/downloads
   - Verify: `terraform --version`

2. **AWS CLI** configured
   - Install: https://aws.amazon.com/cli/
   - Configure: `aws configure`
   - Verify: `aws sts get-caller-identity`

3. **Your AWS credentials** with appropriate permissions

### Step 1: Configure Variables

Edit `terraform.tfvars`:

```hcl
# CHANGE THESE VALUES:
name_prefix = "yourname"              # Use your actual name (e.g., "john")
alert_email = "your@email.com"        # Your email for cost alerts
admin_cidr  = "YOUR_IP/32"            # Your IP for SSH (find at whatismyipaddress.com)

# Optional:
aws_region   = "eu-central-1"            # Keep default or change
ec2_key_name = ""                     # Leave empty unless you need SSH to EC2
```

**Important**: 
- Replace `yourname` with your actual name
- Replace `your@email.com` with your real email
- Replace `YOUR_IP/32` with your actual IP address

### Step 2: Deploy Infrastructure

**On Linux/Mac:**
```bash
cd "c:\Users\Leapfrog\Downloads\AI enable assignment\infrastructure\terraform"
chmod +x deploy.sh
./deploy.sh
```

**On Windows (PowerShell):**
```powershell
cd "c:\Users\Leapfrog\Downloads\AI enable assignment\infrastructure\terraform"
.\deploy.ps1
```

**Manual deployment:**
```bash
# Initialize
terraform init

# Validate
terraform validate

# Plan
terraform plan -out=tfplan

# Review the plan, then apply
terraform apply tfplan
```

### Step 3: Verify Deployment

Check that resources were created:

```bash
# List DynamoDB tables
aws dynamodb list-tables

# Check VPC
aws ec2 describe-vpcs --filters "Name=tag:Project,Values=KEYSAI"

# View outputs
terraform output

# Or view saved outputs
cat outputs.txt
```

## What Gets Created

### Networking
- 1 VPC (10.0.0.0/16)
- 1 Public subnet
- 1 Internet Gateway
- Route tables
- Security groups for vector database

### DynamoDB Tables (5)
1. **{name}-KeystoneLiving-Tenants**
   - Stores tenant information
   - Billing: PAY_PER_REQUEST

2. **{name}-KeystoneLiving-Payments**
   - Stores payment transactions
   - GSI: UnitNumber-Timestamp

3. **{name}-KeystoneLiving-Maintenance**
   - Stores maintenance requests
   - GSI: UnitNumber-CreatedAt

4. **{name}-KeystoneLiving-Leases**
   - Stores lease information
   - GSI: TenantId

5. **{name}-KeystoneLiving-CallLogs**
   - Stores call outcomes
   - TTL enabled (90 days)

### Monitoring & Alerts
- CloudWatch log groups
- SNS topic for alerts
- Budget with 80% and 95% alerts
- CloudWatch alarms for errors and cost

### Estimated Cost
- **Initial**: ~$0.10/day (DynamoDB + minimal services)
- **With EC2 running**: ~$0.35/day (+$0.25/day for t3.micro)
- **During testing**: ~$0.75/day (Bedrock API calls, Lambda, Connect)

## Outputs

After deployment, you'll have these outputs:

```
vpc_id                   = "vpc-xxxxx"
subnet_id                = "subnet-xxxxx"
vector_db_security_group = "sg-xxxxx"
account_id               = "123456789012"
region                   = "eu-central-1"
tenants_table_name       = "yourname-KeystoneLiving-Tenants"
payments_table_name      = "yourname-KeystoneLiving-Payments"
maintenance_table_name   = "yourname-KeystoneLiving-Maintenance"
leases_table_name        = "yourname-KeystoneLiving-Leases"
call_logs_table_name     = "yourname-KeystoneLiving-CallLogs"
```

Save these - you'll need them for other deployment steps!

## Troubleshooting

### "No valid credential sources found"
```bash
# Configure AWS credentials
aws configure
# Enter your Access Key ID, Secret Access Key, and region
```

### "name_prefix is yourname"
Edit `terraform.tfvars` and change `yourname` to your actual name.

### "Provider configuration not present"
```bash
terraform init
```

### "Resource already exists"
You may have partially deployed before. Options:
1. Import existing resources: `terraform import ...`
2. Destroy and recreate: `terraform destroy` then `terraform apply`
3. Remove from state: `terraform state rm ...`

### Check what exists
```bash
# List resources in state
terraform state list

# Show specific resource
terraform state show aws_dynamodb_table.tenants
```

## Useful Commands

### View current state
```bash
terraform show
```

### List all resources
```bash
terraform state list
```

### Get specific output
```bash
terraform output vpc_id
terraform output -json  # All outputs as JSON
```

### Update infrastructure
```bash
# After changing .tf files
terraform plan
terraform apply
```

### Destroy everything
```bash
terraform destroy
```
**Warning**: This will delete all DynamoDB tables and data!

## Cost Monitoring

### Check current AWS costs
```bash
# Today's cost
aws ce get-cost-and-usage \
  --time-period Start=$(date -u -d '1 day ago' +%Y-%m-%d),End=$(date -u +%Y-%m-%d) \
  --granularity DAILY \
  --metrics BlendedCost

# This month
aws ce get-cost-and-usage \
  --time-period Start=$(date -u +%Y-%m-01),End=$(date -u +%Y-%m-%d) \
  --granularity MONTHLY \
  --metrics BlendedCost
```

### Budget status
```bash
aws budgets describe-budget \
  --account-id $(aws sts get-caller-identity --query Account --output text) \
  --budget-name yourname-KeystoneLiving-budget
```

## Next Steps

After Terraform deployment:

1. **Seed DynamoDB tables**
   ```bash
   cd ../../data/dynamodb
   python seed_tables.py
   ```

2. **Deploy Lambda functions**
   ```bash
   cd ../../layer3-tools/lambda-functions
   ./deploy-all.sh
   ```

3. **Deploy vector database**
   ```bash
   cd ../../layer4-rag/vector-db
   ./launch-ec2.sh
   ```

4. **Continue with full setup**
   - See: `../../docs/setup-guide.md`

## Clean Up

When you're done with the assignment:

```bash
# Destroy all resources
terraform destroy

# Confirm by typing: yes
```

This will remove:
- All DynamoDB tables (and data)
- VPC and networking
- Security groups
- CloudWatch logs
- SNS topics
- Budgets and alarms

**Note**: Some resources may incur small charges until fully deleted (log retention, etc.)

## Files in This Directory

- `main.tf` - Main infrastructure (VPC, networking, logging)
- `variables.tf` - Variable definitions
- `dynamodb.tf` - DynamoDB table definitions
- `terraform.tfvars` - Your custom values (edit this!)
- `deploy.sh` - Automated deployment script (Linux/Mac)
- `deploy.ps1` - Automated deployment script (Windows)
- `outputs.tf` - (auto-generated) Output values
- `terraform.tfstate` - Current state (auto-managed, don't edit)
- `tfplan` - Execution plan (temporary)

## Security Notes

- **terraform.tfvars** contains your configuration - don't commit to public repos
- **terraform.tfstate** contains actual resource IDs - keep secure
- Restrict `admin_cidr` to your actual IP address
- Use IAM best practices (least privilege)
- Enable MFA on your AWS account

## Support

- Terraform docs: https://www.terraform.io/docs
- AWS provider docs: https://registry.terraform.io/providers/hashicorp/aws/latest/docs
- Project setup guide: `../../docs/setup-guide.md`
- Troubleshooting: `../../docs/troubleshooting.md`

---

**Ready to deploy? Make sure you've edited `terraform.tfvars` first!**
