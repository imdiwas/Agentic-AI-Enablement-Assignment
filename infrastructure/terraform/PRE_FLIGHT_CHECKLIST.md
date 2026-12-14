# 🛫 Pre-Flight Checklist - Terraform Deployment

Complete this checklist BEFORE running terraform deploy.

## ✅ Prerequisites Check

### 1. Software Installed

- [ ] **Terraform** installed (>= 1.0)
  ```bash
  terraform --version
  # Should show: Terraform v1.x.x or higher
  ```

- [ ] **AWS CLI** installed
  ```bash
  aws --version
  # Should show: aws-cli/2.x.x or higher
  ```

- [ ] **Python** installed (>= 3.11)
  ```bash
  python --version
  # Should show: Python 3.11.x or higher
  ```

### 2. AWS Credentials Configured

- [ ] AWS credentials are set up
  ```bash
  aws sts get-caller-identity
  # Should show your Account ID, UserId, and Arn
  ```

- [ ] Note your AWS Account ID: `_______________________`

- [ ] Note your AWS Region: `_______________________` (default: eu-central-1)

### 3. IAM Permissions

Verify you have permissions for:
- [ ] DynamoDB (CreateTable, PutItem, Query)
- [ ] VPC (CreateVpc, CreateSubnet)
- [ ] EC2 (DescribeInstances, CreateSecurityGroup)
- [ ] CloudWatch (CreateLogGroup, PutMetricAlarm)
- [ ] SNS (CreateTopic, Subscribe)
- [ ] Budgets (CreateBudget)
- [ ] IAM (CreateRole, AttachRolePolicy) - if deploying Lambda later

## 📝 Configuration

### 4. Edit terraform.tfvars

Open `terraform.tfvars` and update:

- [ ] **name_prefix**: Changed from "yourname" to your actual name
  ```
  Current value: _______________________
  ```

- [ ] **alert_email**: Updated to your real email address
  ```
  Current value: _______________________
  ```

- [ ] **admin_cidr**: Updated to your IP address
  ```
  Your IP: _______________________ (from whatismyipaddress.com)
  With /32: _______________________/32
  ```

- [ ] **aws_region**: Confirmed or changed
  ```
  Current value: _______________________
  ```

### 5. Verify Configuration

```bash
# Check your name_prefix is not "yourname"
grep "name_prefix" terraform.tfvars
# Should show your actual name

# Check email is not "your-email@example.com"
grep "alert_email" terraform.tfvars
# Should show your real email
```

## 💰 Cost Awareness

### 6. Budget Understanding

- [ ] I understand the budget cap is **$30**
- [ ] I understand DynamoDB will cost ~**$0.10/day**
- [ ] I will receive email alerts at **$20** and **$28**
- [ ] I know to **stop EC2** instances when not testing
- [ ] I will **monitor costs daily**

### 7. Cost Alerts

- [ ] I have access to the email: `_______________________`
- [ ] I will click "Confirm subscription" in the SNS email
- [ ] I know how to check costs:
  ```bash
  aws ce get-cost-and-usage --time-period Start=2024-01-01,End=2024-01-31 --granularity DAILY --metrics BlendedCost
  ```

## 🎯 Deployment Plan

### 8. What Will Be Created

Understand these resources will be created:

- [ ] **1 VPC** (10.0.0.0/16) in region: `_______________________`
- [ ] **1 Public Subnet** (10.0.1.0/24)
- [ ] **1 Internet Gateway**
- [ ] **1 Security Group** (for vector DB)
- [ ] **5 DynamoDB Tables**:
  - `{name}-KeystoneLiving-Tenants`
  - `{name}-KeystoneLiving-Payments`
  - `{name}-KeystoneLiving-Maintenance`
  - `{name}-KeystoneLiving-Leases`
  - `{name}-KeystoneLiving-CallLogs`
- [ ] **2 CloudWatch Log Groups**
- [ ] **1 SNS Topic** (for alerts)
- [ ] **1 Budget** (with $20 and $28 alerts)
- [ ] **2 CloudWatch Alarms**

### 9. Resource Naming

All resources will be prefixed with: `_______________________-KeystoneLiving`

Example: If name_prefix = "john", table names will be:
- `john-KeystoneLiving-Tenants`
- `john-KeystoneLiving-Payments`
- etc.

## 🔒 Security

### 10. Security Checklist

- [ ] I have restricted `admin_cidr` to my IP (not 0.0.0.0/0)
- [ ] I will not commit `terraform.tfvars` to public repos
- [ ] I will not share my AWS credentials
- [ ] I understand `terraform.tfstate` contains sensitive data
- [ ] I have MFA enabled on my AWS account (recommended)

## 📂 File Verification

### 11. Files Present

Verify these files exist in the current directory:

- [ ] `main.tf` (VPC, networking, monitoring)
- [ ] `dynamodb.tf` (DynamoDB tables)
- [ ] `variables.tf` (variable definitions)
- [ ] `outputs.tf` (output definitions)
- [ ] `terraform.tfvars` (your custom values)
- [ ] `deploy.sh` or `deploy.ps1` (deployment script)

```bash
ls -la
# Should show all files above
```

## 🧪 Pre-Deployment Test

### 12. Terraform Validation

Run these commands to verify everything is ready:

```bash
# Initialize (downloads providers)
terraform init
# Should show: "Terraform has been successfully initialized!"

# Validate configuration
terraform validate
# Should show: "Success! The configuration is valid."

# Format check
terraform fmt -check
# Should show no output or list of files formatted
```

- [ ] `terraform init` succeeded
- [ ] `terraform validate` succeeded
- [ ] `terraform fmt` check passed

## 🚀 Ready to Deploy

### 13. Final Confirmation

- [ ] All checkboxes above are checked ✅
- [ ] I have reviewed the configuration
- [ ] I understand the costs involved
- [ ] I am ready to deploy
- [ ] I have ~10 minutes for deployment
- [ ] I will monitor the deployment progress

### 14. Deployment Command

Choose your deployment method:

**Automated (Recommended):**
- Windows: `.\deploy.ps1`
- Mac/Linux: `./deploy.sh`

**Manual:**
```bash
terraform init
terraform plan -out=tfplan
terraform apply tfplan
```

### 15. Post-Deployment Actions

After successful deployment, I will:

- [ ] Check email for SNS subscription confirmation
- [ ] Verify 5 DynamoDB tables created
- [ ] Save outputs: `terraform output > outputs.txt`
- [ ] Note VPC ID: `_______________________`
- [ ] Note Account ID: `_______________________`
- [ ] Proceed to seed DynamoDB tables
- [ ] Continue with Lambda deployment

## 📞 Support

If you encounter issues:

1. **Read error messages carefully**
2. **Check troubleshooting section** in `README.md`
3. **Verify prerequisites** above
4. **Check AWS Service Health Dashboard**
5. **Review Terraform documentation**

## 🎉 You're Ready!

If all items above are checked, you're ready to deploy.

**Next command:**
```bash
./deploy.ps1    # Windows
# OR
./deploy.sh     # Mac/Linux
```

**Estimated time**: 5-7 minutes

---

**Last check before deploying:**
- [ ] `terraform.tfvars` is edited with MY information
- [ ] I have confirmed AWS credentials work
- [ ] I understand the costs
- [ ] I'm ready to monitor the deployment

**🚀 Ready? Go ahead and run the deployment script!**
