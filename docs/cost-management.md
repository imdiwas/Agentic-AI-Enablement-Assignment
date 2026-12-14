# KEYSAI Cost Management Guide

Complete guide to staying under the $30 budget cap.

## Budget Breakdown

### Target Allocation

| Component | Daily Cost | Monthly Cost | % of Budget |
|-----------|-----------|--------------|-------------|
| DynamoDB (on-demand) | $0.10 | $3.00 | 10% |
| Lambda executions | $0.05 | $1.50 | 5% |
| Bedrock (Claude Haiku) | $0.50 | $15.00 | 50% |
| EC2 t3.micro (8h/day) | $0.33 | $10.00 | 33% |
| Connect calls (testing) | - | $0.50 | 2% |
| **Total Target** | **$0.98** | **$30.00** | **100%** |

### Actual Cost Drivers

1. **Bedrock Claude Haiku**: ~$0.50/day during testing
2. **EC2 t3.micro**: $0.0104/hour × 24h = $0.25/day (if always on)
3. **DynamoDB**: $0.10/day (PAY_PER_REQUEST)
4. **Lambda**: $0.05/day
5. **Other**: $0.08/day (CloudWatch, SNS, etc.)

**Critical**: Stop EC2 when not testing to save ~$7.50/month!

## Cost Monitoring

### Daily Cost Check

```bash
# Today's cost
aws ce get-cost-and-usage \
  --time-period Start=$(date -u -d '1 day ago' +%Y-%m-%d),End=$(date -u +%Y-%m-%d) \
  --granularity DAILY \
  --metrics BlendedCost \
  --group-by Type=SERVICE
```

### Weekly Cost Report

```bash
# Last 7 days
aws ce get-cost-and-usage \
  --time-period Start=$(date -u -d '7 days ago' +%Y-%m-%d),End=$(date -u +%Y-%m-%d) \
  --granularity DAILY \
  --metrics BlendedCost
```

### Cost by Service

```bash
# See which service costs most
aws ce get-cost-and-usage \
  --time-period Start=2024-01-01,End=2024-01-31 \
  --granularity MONTHLY \
  --metrics BlendedCost \
  --group-by Type=SERVICE
```

### Budget Status

```bash
aws budgets describe-budget \
  --account-id YOUR_ACCOUNT_ID \
  --budget-name yourname-KeystoneLiving-budget
```

## Cost Optimization Strategies

### 1. EC2 Management (Saves ~$7.50/month)

**Always stop EC2 when not testing!**

```bash
# Stop EC2
aws ec2 stop-instances --instance-ids $(terraform output -raw vector_db_instance_id)

# Start only when needed
aws ec2 start-instances --instance-ids $(terraform output -raw vector_db_instance_id)

# Check status
aws ec2 describe-instances \
  --instance-ids $(terraform output -raw vector_db_instance_id) \
  --query 'Reservations[0].Instances[0].State.Name'
```

**Cost Impact**:
- Always on: $0.25/day × 30 = $7.50/month
- 8 hours/day: $0.08/day × 30 = $2.40/month
- **Savings**: $5.10/month

### 2. Bedrock Token Optimization (Saves ~$5/month)

**Use Claude Haiku, not Sonnet or Opus**

```python
# In agent config
model_id = "anthropic.claude-3-haiku-20240307-v1:0"  # ✓ Cheapest
# NOT "anthropic.claude-3-sonnet-20240229-v1:0"      # ✗ 3x cost
# NOT "anthropic.claude-3-opus-20240229-v1:0"        # ✗ 15x cost
```

**Cost per 1M tokens**:
- Haiku: $0.25 input, $1.25 output
- Sonnet: $3.00 input, $15.00 output (12x more!)
- Opus: $15.00 input, $75.00 output (60x more!)

**Keep prompts concise**:
- System prompt: < 2000 tokens
- User input: < 500 tokens
- Tool results: < 500 tokens

**Token tracking**:
```bash
curl YOUR_AGENT_ENDPOINT/metrics
```

### 3. TTS Optimization (Saves ~$3/month)

**Use Polly NTTS (Neural TTS), not Amazon Nova Sonic**

```python
# Polly NTTS (Standard Neural)
voice_id = "Joanna"
engine = "neural"
# Cost: $16 per 1M characters

# NOT Nova Sonic
# Cost: $60 per 1M characters (3.75x more!)
```

**Justification for Nova Sonic**: Only if you need:
- Ultra-low latency (< 300ms)
- Extremely natural prosody
- Document in submission

### 4. DynamoDB Optimization (Saves ~$2/month)

**Use PAY_PER_REQUEST (on-demand)**

Already configured in Terraform. No provisioned capacity.

**Optimize queries**:
- Use indexes for common queries
- Avoid scans
- Batch operations where possible

```python
# Good: Query with index
table.query(
    IndexName='UnitNumberTimestampIndex',
    KeyConditionExpression='unit_number = :unit',
    Limit=10
)

# Bad: Full table scan
table.scan()  # Expensive!
```

### 5. Lambda Optimization (Saves ~$1/month)

**Keep memory low**:
```python
# Lambda configuration
memory_size = 512  # MB (minimum needed)
timeout = 30       # seconds
```

**Optimize cold starts**:
- Keep deployment packages small
- Use Lambda layers for dependencies
- Minimal initialization code

### 6. Connect Optimization (Saves ~$2/month)

**Minimize call time during testing**:
- Write efficient test scripts
- Use API tests instead of phone tests when possible
- Batch test executions

**Connect costs**:
- Phone number: $0.03/day
- Inbound call: $0.018/minute
- Usage-based charges

**20 test scenarios × 3 min each = 60 minutes**
60 min × $0.018 = **$1.08 per full test run**

Limit to 3-4 full test runs = $3-4 total

### 7. CloudWatch Logs (Saves ~$0.50/month)

**Set retention to 7 days**:
Already configured in Terraform.

```python
retention_in_days = 7  # Not 30 or indefinite
```

**Avoid excessive logging**:
```python
# Good: Log important events
logger.info(f"Payment processed: {txn_id}")

# Bad: Log everything
logger.debug(f"Variable x={x}, y={y}, z={z}...")  # Too verbose
```

## Cost Alerts

### Budget Alarms (Already Configured)

Terraform creates:
1. Email at 80% of budget ($24)
2. Email at 95% of budget ($28.50)

### Custom CloudWatch Alarm

```bash
aws cloudwatch put-metric-alarm \
  --alarm-name yourname-KeystoneLiving-budget-20 \
  --alarm-description "Alert at $20" \
  --metric-name EstimatedCharges \
  --namespace AWS/Billing \
  --statistic Maximum \
  --period 21600 \
  --threshold 20 \
  --comparison-operator GreaterThanThreshold \
  --evaluation-periods 1
```

## Daily Cost Checklist

### Morning Routine

```bash
# 1. Check yesterday's cost
aws ce get-cost-and-usage \
  --time-period Start=$(date -u -d '1 day ago' +%Y-%m-%d),End=$(date -u +%Y-%m-%d) \
  --granularity DAILY \
  --metrics BlendedCost

# 2. Check EC2 status
aws ec2 describe-instances \
  --instance-ids $(terraform output -raw vector_db_instance_id) \
  --query 'Reservations[0].Instances[0].State.Name'

# 3. If stopped and not testing today, do nothing
# 4. If testing today, start EC2
```

### Evening Routine

```bash
# Stop EC2 at end of day
aws ec2 stop-instances --instance-ids $(terraform output -raw vector_db_instance_id)
```

## Weekly Cost Review

```bash
cd cost-tracking
python generate-cost-report.py --week
```

Expected weekly spend:
- Week 1 (setup): ~$8-10
- Week 2 (testing): ~$12-15
- Week 3 (final tests): ~$5-8
- **Total**: ~$25-33

## Cost Tracking Dashboard

### AWS Cost Explorer

1. Navigate to: https://console.aws.amazon.com/cost-management/home
2. Create custom report:
   - Group by: Service
   - Filter: Tags.Project = KEYSAI
   - Time range: Last 30 days

### Export Cost Data

```bash
aws ce get-cost-and-usage \
  --time-period Start=2024-01-01,End=2024-01-31 \
  --granularity DAILY \
  --metrics BlendedCost \
  --group-by Type=SERVICE \
  --output json > cost-report.json
```

### Visualize Costs

```bash
cd cost-tracking
python visualize-costs.py cost-report.json
```

Generates `cost-breakdown.png` with charts.

## If You Exceed Budget

### At $28 (Warning)

1. **Stop all non-essential services**
   ```bash
   aws ec2 stop-instances --instance-ids $(terraform output -raw vector_db_instance_id)
   ```

2. **Identify cost driver**
   ```bash
   aws ce get-cost-and-usage \
     --time-period Start=$(date -u -d '7 days ago' +%Y-%m-%d),End=$(date -u +%Y-%m-%d) \
     --granularity DAILY \
     --metrics BlendedCost \
     --group-by Type=SERVICE
   ```

3. **Document the cause**
   - What service?
   - Why higher than expected?
   - Was it unavoidable?

### At $30 (Budget Cap)

1. **Document the situation** in `cost-tracking/aws-cost-report.md`:
   ```markdown
   ## Budget Exceeded
   
   **Total Spend**: $32.50
   **Budget**: $30.00
   **Overage**: $2.50
   
   ### Root Cause
   - Bedrock API calls during extended testing
   - 100k additional tokens due to [reason]
   
   ### Why Unavoidable
   - Required for comprehensive evaluation
   - Testing 20 scenarios with multiple iterations
   - Bug fixes required re-testing
   
   ### Cost Breakdown
   - Bedrock: $18.00 (60%)
   - EC2: $8.50 (28%)
   - Connect: $3.00 (10%)
   - Other: $1.00 (3%)
   ```

2. **Take Cost Explorer screenshot**
   - Show total monthly spend
   - Show breakdown by service
   - Save as `cost-tracking/aws-cost-screenshot.png`

3. **Include in submission**

## Cost Estimation Tool

```bash
cd cost-tracking
python estimate-costs.py --scenario full-deployment
```

Output:
```
Estimated Monthly Cost:
  DynamoDB: $3.00
  Lambda: $1.50
  Bedrock (Haiku): $15.00
  EC2 (8h/day): $2.40
  Connect: $1.50
  Other: $1.60
  -------------------
  Total: $25.00

Runway: 5 days over budget
Recommendation: Reduce Bedrock usage or EC2 hours
```

## Token Cost Calculator

```bash
# Calculate cost for specific usage
python calculate-token-cost.py \
  --input-tokens 50000 \
  --output-tokens 25000 \
  --model haiku
```

Output:
```
Model: Claude Haiku
Input tokens: 50,000
Output tokens: 25,000
---
Input cost: $0.0125
Output cost: $0.0313
Total cost: $0.0438
```

## Best Practices Summary

### DO:
✓ Stop EC2 instance when not testing
✓ Use Claude Haiku (cheapest LLM)
✓ Use Polly NTTS (cheapest TTS)
✓ Set log retention to 7 days
✓ Use PAY_PER_REQUEST for DynamoDB
✓ Monitor costs daily
✓ Set up budget alerts

### DON'T:
✗ Leave EC2 running overnight
✗ Use Claude Sonnet or Opus
✗ Use Nova Sonic without justification
✗ Provision DynamoDB capacity
✗ Keep indefinite log retention
✗ Ignore cost alerts
✗ Run excessive test iterations

## Final Submission

### Required: Cost Explorer Screenshot

1. Navigate to AWS Cost Explorer
2. Set date range: Full assignment period
3. Group by: Service
4. Take screenshot showing:
   - Total spend
   - Breakdown by service
   - Budget comparison

5. Save as: `cost-tracking/aws-cost-screenshot.png`

### If Under Budget ($30)

Great! Just include screenshot.

### If Over Budget ($30)

Include:
1. Screenshot
2. Written explanation in `cost-tracking/aws-cost-report.md`
3. What caused overage
4. Why it couldn't be avoided
5. What you did to minimize it

---

**Goal**: Complete assignment under $30 with comprehensive testing and documentation.
