# 🎯 START HERE - Deploy KEYSAI Terraform Infrastructure

## 👉 Follow These 3 Simple Steps

### Step 1: Edit Configuration (2 minutes) ✏️

1. Open this file in a text editor:
   ```
   infrastructure/terraform/terraform.tfvars
   ```

2. Change these 3 lines:
   ```hcl
   name_prefix = "yourname"              # ← Type YOUR name here (e.g., "john")
   alert_email = "your-email@example.com" # ← Type YOUR email here
   admin_cidr  = "0.0.0.0/0"             # ← Type YOUR IP/32 here
   ```

3. **Find your IP address**: Go to https://whatismyipaddress.com/
   - Copy the IP address
   - Add `/32` at the end
   - Example: If your IP is `123.45.67.89`, use `123.45.67.89/32`

4. **Save the file**

**Example of what it should look like:**
```hcl
name_prefix = "john"
alert_email = "john@gmail.com"
admin_cidr  = "123.45.67.89/32"
```

---

### Step 2: Open Terminal in Terraform Directory 💻

**On Windows:**
1. Open **PowerShell** (not Command Prompt)
2. Run this command:
   ```powershell
   cd "c:\Users\Leapfrog\Downloads\AI enable assignment\infrastructure\terraform"
   ```

**On Mac/Linux:**
1. Open **Terminal**
2. Run this command:
   ```bash
   cd "/c/Users/Leapfrog/Downloads/AI enable assignment/infrastructure/terraform"
   ```

---

### Step 3: Run Deployment Script ▶️

**On Windows (PowerShell):**
```powershell
.\deploy.ps1
```

**On Mac/Linux (Terminal):**
```bash
chmod +x deploy.sh
./deploy.sh
```

**That's it! The script will:**
- ✅ Check prerequisites
- ✅ Initialize Terraform
- ✅ Create deployment plan
- ✅ Ask for confirmation
- ✅ Deploy all infrastructure (~5-7 minutes)
- ✅ Show you what was created

---

## 🎬 What Happens During Deployment

### You'll See:
1. **Initialization** (30 seconds)
   - Downloads AWS provider
   - Prepares Terraform

2. **Planning** (1 minute)
   - Shows what will be created
   - Estimates resources

3. **Confirmation Prompt**
   - Type: `yes` and press Enter

4. **Deployment** (3-5 minutes)
   - Creates VPC and networking
   - Creates 5 DynamoDB tables
   - Sets up monitoring and alerts
   - Shows progress for each resource

5. **Completion**
   - Shows summary of created resources
   - Displays next steps

### Expected Output:
```
✓ Terraform initialized
✓ Configuration valid
✓ Plan created
...
Apply complete! Resources: 15 added, 0 changed, 0 destroyed.

vpc_id = "vpc-xxxxx"
tenants_table_name = "john-KeystoneLiving-Tenants"
...
```

---

## ⚠️ Before You Start

### Make Sure You Have:
- [x] **Terraform installed** - Run `terraform --version` to check
  - Not installed? Download: https://www.terraform.io/downloads

- [x] **AWS CLI configured** - Run `aws sts get-caller-identity` to check
  - Not configured? Run `aws configure` and enter your credentials

- [x] **Internet connection** - Needed to download providers and create AWS resources

### Time Required:
- ⏱️ **Configuration**: 2 minutes
- ⏱️ **Deployment**: 5-7 minutes
- ⏱️ **Total**: ~10 minutes

### Cost:
- 💰 **Initial cost**: ~$0.10/day (just DynamoDB)
- 💰 **Budget**: $30 total for the assignment
- 💰 **Alerts**: Email at $20 and $28

---

## 🆘 Troubleshooting

### "terraform: command not found"
**Problem**: Terraform is not installed
**Solution**: 
1. Download from https://www.terraform.io/downloads
2. Install and restart terminal

### "No valid credential sources found"
**Problem**: AWS credentials not configured
**Solution**: 
```bash
aws configure
# Enter your:
# - AWS Access Key ID
# - AWS Secret Access Key
# - Default region (eu-central-1)
# - Default output format (json)
```

### "name_prefix is yourname"
**Problem**: You didn't edit `terraform.tfvars`
**Solution**: Go back to Step 1 and edit the file with YOUR information

### Script won't run (Windows)
**Problem**: PowerShell execution policy
**Solution**: 
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\deploy.ps1
```

---

## ✅ After Deployment Succeeds

### 1. Check Your Email
- Look for email from AWS SNS
- Subject: "AWS Notification - Subscription Confirmation"
- **Click "Confirm subscription"**

### 2. Verify DynamoDB Tables
```bash
aws dynamodb list-tables
```
You should see 5 tables:
- `yourname-KeystoneLiving-Tenants`
- `yourname-KeystoneLiving-Payments`
- `yourname-KeystoneLiving-Maintenance`
- `yourname-KeystoneLiving-Leases`
- `yourname-KeystoneLiving-CallLogs`

### 3. Save Outputs
The deployment saves outputs automatically to:
- `outputs.json` (machine-readable)
- `outputs.txt` (human-readable)

You can also view anytime:
```bash
terraform output
```

### 4. Next Steps
Continue with:
1. **Seed DynamoDB tables**: `cd ../../data/dynamodb && python seed_tables.py`
2. **Deploy Lambda functions**: See `docs/setup-guide.md`
3. **Deploy vector database**: See `docs/setup-guide.md`

---

## 📊 What Was Created

After successful deployment, you'll have:

| Resource | Quantity | Purpose |
|----------|----------|---------|
| VPC | 1 | Network isolation |
| Subnet | 1 | Public subnet for EC2 |
| Internet Gateway | 1 | Internet access |
| Security Group | 1 | EC2 firewall rules |
| DynamoDB Tables | 5 | Data storage |
| CloudWatch Log Groups | 2 | Logging |
| SNS Topic | 1 | Email alerts |
| Budget | 1 | Cost monitoring |
| CloudWatch Alarms | 2 | Error & cost alerts |
| **Total** | **15** | **Complete infrastructure** |

---

## 🗑️ To Remove Everything Later

When you're done with the assignment:

```bash
cd infrastructure/terraform
terraform destroy
# Type: yes
```

**Warning**: This deletes all data! Only do this when completely done.

---

## 📚 Additional Resources

- **Full deployment guide**: `docs/setup-guide.md`
- **Terraform README**: `infrastructure/terraform/README.md`
- **Pre-flight checklist**: `infrastructure/terraform/PRE_FLIGHT_CHECKLIST.md`
- **Cost management**: `docs/cost-management.md`

---

## 🎯 Ready? Let's Go!

1. ✏️ **Edit** `terraform.tfvars` with your info
2. 💻 **Open terminal** in terraform directory
3. ▶️ **Run** `.\deploy.ps1` (Windows) or `./deploy.sh` (Mac/Linux)
4. ⏳ **Wait** 5-7 minutes
5. ✅ **Verify** tables created
6. ➡️ **Continue** to next step

---

**Current location**: 
```
c:\Users\Leapfrog\Downloads\AI enable assignment\infrastructure\terraform
```

**Next command** (Windows):
```powershell
.\deploy.ps1
```

**Next command** (Mac/Linux):
```bash
./deploy.sh
```

**🚀 You got this! Let's deploy!**
