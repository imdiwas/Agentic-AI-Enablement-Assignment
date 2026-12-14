# 🚀 Deploy Terraform Infrastructure NOW

Follow these steps to deploy the KEYSAI infrastructure.

## ⚡ Quick Deploy (3 steps)

### Step 1: Edit Configuration (2 minutes)

Open `terraform.tfvars` and change these 3 values:

```hcl
name_prefix = "john"              # ← CHANGE TO YOUR NAME
alert_email = "john@email.com"    # ← CHANGE TO YOUR EMAIL  
admin_cidr  = "1.2.3.4/32"       # ← CHANGE TO YOUR IP
```

**Find your IP**: Go to https://whatismyipaddress.com/

### Step 2: Open Terminal

**Windows (PowerShell):**
```powershell
cd "c:\Users\Leapfrog\Downloads\AI enable assignment\infrastructure\terraform"
```

**Mac/Linux (Bash):**
```bash
cd "/c/Users/Leapfrog/Downloads/AI enable assignment/infrastructure/terraform"
```

### Step 3: Deploy!

**Windows:**
```powershell
.\deploy.ps1
```

**Mac/Linux:**
```bash
chmod +x deploy.sh
./deploy.sh
```

**Manual (any platform):**
```bash
terraform init
terraform plan -out=tfplan
terraform apply tfplan
```

## ✅ What to Expect

### Deployment Time
- **Initialization**: 30 seconds
- **Planning**: 1 minute
- **Deployment**: 3-5 minutes
- **Total**: ~5-7 minutes

### Resources Created
- ✓ 1 VPC with networking
- ✓ 5 DynamoDB tables
- ✓ Security groups
- ✓ CloudWatch logs
- ✓ Budget alerts
- ✓ SNS topic

### Cost
- **Immediate**: ~$0.10/day
- **Budget**: $30 total (alerts at $20 and $28)

## 📊 Verify Deployment

After deployment completes:

```bash
# Check DynamoDB tables
aws dynamodb list-tables

# View outputs
terraform output

# Check VPC
aws ec2 describe-vpcs --filters "Name=tag:Project,Values=KEYSAI"
```

You should see 5 tables named like:
- `yourname-KeystoneLiving-Tenants`
- `yourname-KeystoneLiving-Payments`
- `yourname-KeystoneLiving-Maintenance`
- `yourname-KeystoneLiving-Leases`
- `yourname-KeystoneLiving-CallLogs`

## ⚠️ Troubleshooting

### "AWS credentials not configured"
```bash
aws configure
# Enter your Access Key ID, Secret Access Key, and default region
```

### "name_prefix is yourname"
You forgot to edit `terraform.tfvars`! Change `yourname` to your actual name.

### "Terraform not found"
Install Terraform: https://www.terraform.io/downloads

### "Provider not available"
```bash
terraform init
```

## 📋 Next Steps

After successful deployment:

1. **Check your email** for budget alert confirmation (click to confirm)

2. **Save the outputs**:
   ```bash
   terraform output > outputs.txt
   ```

3. **Seed DynamoDB tables** (next step):
   ```bash
   cd ../../data/dynamodb
   python seed_tables.py
   ```

4. **Continue deployment**:
   - Lambda functions
   - Vector database
   - Agent runtime
   - See: `docs/setup-guide.md`

## 💰 Cost Check

Check your current spend:

```bash
aws ce get-cost-and-usage \
  --time-period Start=$(date -u -d '1 day ago' +%Y-%m-%d),End=$(date -u +%Y-%m-%d) \
  --granularity DAILY \
  --metrics BlendedCost
```

## 🗑️ Destroy (if needed)

To remove everything:

```bash
terraform destroy
# Type: yes
```

**Warning**: This deletes all data!

---

## 🎯 Ready? Let's Deploy!

1. ✏️ Edit `terraform.tfvars`
2. 💻 Open terminal in this directory
3. ▶️ Run `./deploy.ps1` (Windows) or `./deploy.sh` (Mac/Linux)
4. ⏳ Wait 5-7 minutes
5. ✅ Verify tables created
6. 📧 Check email for budget alert
7. ➡️ Continue to next step

**Let's go! 🚀**
