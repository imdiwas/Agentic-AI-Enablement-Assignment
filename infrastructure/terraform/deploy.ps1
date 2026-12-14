# KEYSAI Terraform Deployment Script (PowerShell)
# For Windows users

Write-Host "==================================" -ForegroundColor Blue
Write-Host "KEYSAI Terraform Deployment" -ForegroundColor Blue
Write-Host "==================================" -ForegroundColor Blue
Write-Host ""

# Check if Terraform is installed
Write-Host "Checking prerequisites..." -ForegroundColor Cyan
if (!(Get-Command terraform -ErrorAction SilentlyContinue)) {
    Write-Host "Error: Terraform is not installed" -ForegroundColor Red
    Write-Host "Install from: https://www.terraform.io/downloads"
    exit 1
}
Write-Host "✓ Terraform installed" -ForegroundColor Green

# Check if AWS CLI is installed
if (!(Get-Command aws -ErrorAction SilentlyContinue)) {
    Write-Host "Error: AWS CLI is not installed" -ForegroundColor Red
    Write-Host "Install from: https://aws.amazon.com/cli/"
    exit 1
}
Write-Host "✓ AWS CLI installed" -ForegroundColor Green

# Check AWS credentials
Write-Host "Checking AWS credentials..." -ForegroundColor Cyan
try {
    $accountId = aws sts get-caller-identity --query Account --output text
    Write-Host "✓ AWS Account ID: $accountId" -ForegroundColor Green
} catch {
    Write-Host "Error: AWS credentials not configured" -ForegroundColor Red
    Write-Host "Run: aws configure"
    exit 1
}
Write-Host ""

# Check if terraform.tfvars exists
if (!(Test-Path "terraform.tfvars")) {
    Write-Host "Error: terraform.tfvars not found" -ForegroundColor Red
    Write-Host "Please create terraform.tfvars with your configuration"
    exit 1
}

# Read name_prefix from terraform.tfvars
$namePrefix = (Get-Content terraform.tfvars | Select-String 'name_prefix\s*=\s*"([^"]*)"').Matches.Groups[1].Value
if ($namePrefix -eq "yourname") {
    Write-Host "Error: Please update name_prefix in terraform.tfvars" -ForegroundColor Red
    Write-Host "Change 'yourname' to your actual name"
    exit 1
}

Write-Host "Configuration:" -ForegroundColor Blue
Write-Host "  Name Prefix: $namePrefix"
Write-Host "  Account ID: $accountId"
Write-Host ""

# Step 1: Initialize Terraform
Write-Host "Step 1: Initializing Terraform..." -ForegroundColor Cyan
terraform init -upgrade
if ($LASTEXITCODE -ne 0) {
    Write-Host "Error: Terraform init failed" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Terraform initialized" -ForegroundColor Green
Write-Host ""

# Step 2: Validate configuration
Write-Host "Step 2: Validating Terraform configuration..." -ForegroundColor Cyan
terraform validate
if ($LASTEXITCODE -ne 0) {
    Write-Host "Error: Validation failed" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Configuration valid" -ForegroundColor Green
Write-Host ""

# Step 3: Format check
Write-Host "Step 3: Checking Terraform formatting..." -ForegroundColor Cyan
terraform fmt -check
if ($LASTEXITCODE -ne 0) {
    Write-Host "Formatting files..." -ForegroundColor Yellow
    terraform fmt
}
Write-Host "✓ Formatting checked" -ForegroundColor Green
Write-Host ""

# Step 4: Plan
Write-Host "Step 4: Creating Terraform plan..." -ForegroundColor Cyan
terraform plan -out=tfplan
if ($LASTEXITCODE -ne 0) {
    Write-Host "Error: Planning failed" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Plan created" -ForegroundColor Green
Write-Host ""

# Confirm deployment
Write-Host "===========================================" -ForegroundColor Yellow
Write-Host "Review the plan above carefully!" -ForegroundColor Yellow
Write-Host "===========================================" -ForegroundColor Yellow
Write-Host ""
Write-Host "This will create:"
Write-Host "  • 1 VPC with subnet and internet gateway"
Write-Host "  • 5 DynamoDB tables (Tenants, Payments, Maintenance, Leases, CallLogs)"
Write-Host "  • Security groups for EC2 vector database"
Write-Host "  • CloudWatch log groups"
Write-Host "  • SNS topic for alerts"
Write-Host "  • Budget with cost alerts"
Write-Host "  • CloudWatch alarms"
Write-Host ""
Write-Host "Estimated initial cost: ~`$0.50/day (with EC2 stopped)" -ForegroundColor Yellow
Write-Host ""

$confirmation = Read-Host "Do you want to proceed with deployment? (yes/no)"
if ($confirmation -ne "yes") {
    Write-Host "Deployment cancelled."
    exit 0
}

# Step 5: Apply
Write-Host ""
Write-Host "Step 5: Applying Terraform configuration..." -ForegroundColor Cyan
terraform apply tfplan
if ($LASTEXITCODE -ne 0) {
    Write-Host "Error: Apply failed" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Infrastructure deployed!" -ForegroundColor Green
Write-Host ""

# Step 6: Save outputs
Write-Host "Step 6: Saving outputs..." -ForegroundColor Cyan
terraform output -json | Out-File -Encoding UTF8 outputs.json
terraform output | Out-File -Encoding UTF8 outputs.txt
Write-Host "✓ Outputs saved to outputs.json and outputs.txt" -ForegroundColor Green
Write-Host ""

# Display important outputs
Write-Host "===========================================" -ForegroundColor Blue
Write-Host "Deployment Complete!" -ForegroundColor Blue
Write-Host "===========================================" -ForegroundColor Blue
Write-Host ""
Write-Host "Important Information:" -ForegroundColor Green
Write-Host ""

$vpcId = terraform output -raw vpc_id 2>$null
$subnetId = terraform output -raw subnet_id 2>$null
$region = terraform output -raw region 2>$null

Write-Host "VPC ID: $vpcId"
Write-Host "Subnet ID: $subnetId"
Write-Host "Account ID: $accountId"
Write-Host "Region: $region"
Write-Host ""

Write-Host "DynamoDB Tables Created:" -ForegroundColor Yellow
$tenantsTable = terraform output -raw tenants_table_name 2>$null
$paymentsTable = terraform output -raw payments_table_name 2>$null
$maintenanceTable = terraform output -raw maintenance_table_name 2>$null
$leasesTable = terraform output -raw leases_table_name 2>$null
$callLogsTable = terraform output -raw call_logs_table_name 2>$null

Write-Host "  • $tenantsTable"
Write-Host "  • $paymentsTable"
Write-Host "  • $maintenanceTable"
Write-Host "  • $leasesTable"
Write-Host "  • $callLogsTable"
Write-Host ""

Write-Host "Next Steps:" -ForegroundColor Green
Write-Host "1. Seed DynamoDB tables: cd ..\..\data\dynamodb ; python seed_tables.py"
Write-Host "2. Deploy Lambda tools: cd ..\..\layer3-tools\lambda-functions ; .\deploy-all.ps1"
Write-Host "3. Deploy vector database: cd ..\..\layer4-rag\vector-db ; .\launch-ec2.ps1"
Write-Host "4. Continue with setup-guide.md for remaining steps"
Write-Host ""

Write-Host "Cost Management:" -ForegroundColor Yellow
Write-Host "• Monitor daily: aws ce get-cost-and-usage ..."
Write-Host "• Budget alerts configured at `$20 and `$28"
Write-Host "• Check your email for alert confirmation"
Write-Host ""

Write-Host "Deployment log saved!" -ForegroundColor Green
Write-Host "Outputs: outputs.json, outputs.txt"
Write-Host ""
