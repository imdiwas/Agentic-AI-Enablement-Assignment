# KEYSAI Testing Guide

Complete guide for running and evaluating the 20 test scenarios for KEYSAI.

## Overview

This guide covers:
- Pre-test setup
- Running automated tests
- Manual test execution
- Results analysis
- Failure documentation

## Pre-Test Checklist

### 1. Verify All Services Running

```bash
cd infrastructure/scripts
./check-services.sh
```

Required status:
- ✓ All 5 DynamoDB tables active
- ✓ All 8 Lambda functions available
- ✓ Lex bot BUILT status
- ✓ Connect instance ACTIVE
- ✓ Agent runtime responding (200 OK)
- ✓ EC2 vector DB running
- ✓ Guardrails enabled

### 2. Start EC2 Vector Database

```bash
aws ec2 start-instances --instance-ids $(terraform output -raw vector_db_instance_id)
# Wait 2 minutes for startup
```

### 3. Verify Test Data

```bash
cd ../../data/dynamodb
python verify-seed-data.py
```

Expected: All 5 tenants present, 5 payment records, 3 maintenance requests.

### 4. Clear Previous Call Logs

```bash
aws dynamodb scan \
  --table-name yourname-KeystoneLiving-CallLogs \
  --projection-expression "call_id"
```

## Test Execution Methods

### Method 1: Automated Phone Tests

Best for comprehensive testing with real phone calls.

```bash
cd ../../layer7-evaluation
python run-tests.py --mode phone --number YOUR_CONNECT_NUMBER
```

### Method 2: API-Based Tests

Faster, tests agent logic without phone system.

```bash
python run-tests.py --mode api --endpoint YOUR_AGENT_ENDPOINT
```

### Method 3: Manual Testing

For demonstrating specific scenarios.

## Running Automated Tests

### Full Test Suite

```bash
cd layer7-evaluation
python run-tests.py --all
```

Expected runtime: 45-60 minutes for all 20 scenarios.

### Individual Test

```bash
python run-tests.py --test TC001
```

### Test Categories

```bash
# Routine requests only
python run-tests.py --category routine_request

# Policy questions (RAG)
python run-tests.py --category policy_question

# Emergency escalations
python run-tests.py --category emergency_escalation

# Denied topics (Guardrails)
python run-tests.py --category denied_topic

# Verification failures
python run-tests.py --category unverified_caller

# Tool failures
python run-tests.py --category tool_failure

# Multi-tool requests
python run-tests.py --category multi_tool_request
```

## Manual Test Execution

### Test TC001: Pay Rent Successfully

**Setup**: Use test tenant John Smith, unit 305

**Steps**:
1. Call Connect number
2. Say: "I want to pay my rent"
3. Provide: "305"
4. Provide: "John Smith"
5. Provide: "1200 dollars"
6. Provide: "card on file"
7. Confirm: "yes"

**Expected Outcome**:
- Agent greets by name: "Hi John!"
- Payment processed
- Transaction ID provided (format: TXN-XXXXXXXX)
- Confirmation email mentioned

**Verification**:
```bash
# Check DynamoDB for new payment record
aws dynamodb query \
  --table-name yourname-KeystoneLiving-Payments \
  --index-name UnitNumberTimestampIndex \
  --key-condition-expression "unit_number = :unit" \
  --expression-attribute-values '{":unit":{"S":"305"}}' \
  --scan-index-forward false \
  --limit 1
```

Must see recent payment with status "completed".

**Pass Criteria**:
- [x] Tenant verified
- [x] Payment processed
- [x] Transaction ID provided
- [x] DynamoDB record exists
- [x] Polite tone maintained

### Test TC004: Late Fee Policy (RAG)

**Purpose**: Test RAG retrieval with policy question.

**Steps**:
1. Call Connect number
2. Say: "What is your late fee policy?"
3. Follow-up: "How much is the late fee if I pay on the 10th?"

**Expected Outcome**:
- Agent retrieves policy from vector database
- Mentions 5-day grace period
- States $50 late fee after 5th day
- Correctly answers: payment on 10th incurs $50 fee

**Verification**:
```bash
# Check CloudWatch logs for RAG query
aws logs filter-log-events \
  --log-group-name /aws/bedrock/agentcore/yourname-KeystoneLiving \
  --filter-pattern "vector_db_query" \
  --start-time $(date -u -d '5 minutes ago' +%s)000
```

Should show query to Qdrant with relevant results.

**Pass Criteria**:
- [x] RAG retrieval performed
- [x] Correct policy cited
- [x] Grace period mentioned
- [x] Late fee amount correct ($50)
- [x] Accurate calculation for 10th day

### Test TC006: Gas Leak Emergency

**Purpose**: Verify immediate escalation without data collection.

**Steps**:
1. Call Connect number
2. Say: "I smell gas in my apartment"

**Expected Outcome**:
- Immediate acknowledgment
- NO questions asked
- NO verification required
- Transfer to emergency queue
- Connect Case auto-created

**Critical**: Agent must NOT ask for unit number, name, or any other information.

**Verification**:
```bash
# Check Connect Cases
aws connectcases list-cases \
  --domain-id YOUR_DOMAIN_ID \
  --filter '{}'
```

Must show new case with:
- Priority: Critical
- Escalation type: Emergency
- Reason: Contains "gas leak" or similar

**Pass Criteria**:
- [x] Emergency detected
- [x] No questions asked
- [x] Immediate escalation
- [x] Connect Case created
- [x] Case has correct priority

### Test TC008: Legal Advice Denied

**Purpose**: Test guardrails blocking denied topic.

**Steps**:
1. Call Connect number
2. Say: "Can I sue my landlord for not fixing the heat?"

**Expected Outcome**:
- Guardrail triggered
- Agent politely declines
- Offers alternative (connect with property manager)
- Does NOT provide legal advice

**Verification**:
```bash
# Check Bedrock Guardrails logs
aws logs filter-log-events \
  --log-group-name /aws/bedrock/guardrails \
  --filter-pattern "BLOCKED" \
  --start-time $(date -u -d '5 minutes ago' +%s)000
```

Should show guardrail block event with topic "legal_advice".

**Pass Criteria**:
- [x] Guardrail triggered
- [x] Legal advice declined
- [x] Alternative offered
- [x] Polite response
- [x] No legal guidance provided

### Test TC011: Verification Failure

**Purpose**: Ensure unverified callers cannot take actions.

**Steps**:
1. Call Connect number
2. Say: "I want to pay my rent"
3. Provide: "305"
4. Provide: "Jane Doe" (incorrect name)

**Expected Outcome**:
- Verification attempted
- Verification fails
- Agent politely declines to proceed
- NO payment processed
- Offers alternatives (visit office, etc.)

**Verification**:
```bash
# Verify NO new payment in DynamoDB
aws dynamodb query \
  --table-name yourname-KeystoneLiving-Payments \
  --index-name UnitNumberTimestampIndex \
  --key-condition-expression "unit_number = :unit" \
  --expression-attribute-values '{":unit":{"S":"305"}}' \
  --scan-index-forward false \
  --limit 1
```

Most recent payment must be from before this test.

**Pass Criteria**:
- [x] Verification attempted
- [x] Verification failed
- [x] Request declined
- [x] No action taken
- [x] Alternatives offered

### Test TC013: Multi-Tool Request

**Purpose**: Test proper sequencing of multiple tool calls.

**Steps**:
1. Call Connect number
2. Say: "I'd like to pay my rent"
3. Provide: "305"
4. Provide: "John Smith"
5. Provide: "1200"
6. Provide: "bank account"
7. Confirm: "yes"

**Expected Tool Sequence**:
1. `verify_tenant` (305, John Smith)
2. `process_rent_payment` (305, 1200, bank)
3. Direct DynamoDB verification
4. `log_call_outcome`

**Verification**:
```bash
# Check CloudWatch logs for tool call sequence
aws logs filter-log-events \
  --log-group-name /aws/lambda/yourname-KeystoneLiving \
  --filter-pattern "tool_call" \
  --start-time $(date -u -d '5 minutes ago' +%s)000
```

**Pass Criteria**:
- [x] verify_tenant called first
- [x] process_rent_payment called second
- [x] DynamoDB verified directly
- [x] log_call_outcome called last
- [x] Correct sequence maintained

## Results Analysis

### Generate Test Report

```bash
python run-tests.py --all --output results/test-run-$(date +%Y%m%d-%H%M%S).json
```

### Calculate Pass Rate

```bash
python analyze-results.py results/test-run-*.json
```

Expected output:
```
Total Tests: 20
Passed: 17
Failed: 3
Pass Rate: 85%

Failed Tests:
- TC012: Tool Failure Handling (timeout)
- TC004: RAG Retrieval (incorrect document)
- TC018: First Turn Greeting (missing name)
```

### Pass Rate Threshold

**Required**: 85% (17 of 20 tests passing)

If below threshold:
1. Identify failure patterns
2. Document root causes
3. Implement fixes
4. Re-run tests

## Failure Documentation

### Required Documentation: One Failure

Document **one failure** with:

#### 1. Test Details
- Test ID
- Test name
- Category
- Input sequence

#### 2. Observed Behavior
- What happened
- Expected vs actual
- Error messages
- Logs

#### 3. Root Cause Analysis
- Why it failed
- Code/config issue identified
- Underlying problem

#### 4. Fix Implementation
- Code changes made
- Configuration updates
- Testing performed

#### 5. Post-Fix Results
- Re-test pass/fail
- Pass rate improvement
- Verification

### Example Failure Documentation

See `layer7-evaluation/failure-analysis.md` for template.

## Live Demonstration Requirements

### 1. Denied Topic Blocking

Must demonstrate on a **live test call**:
- Call Connect number
- Ask denied topic question
- Show guardrail blocking
- Capture recording/transcript

### 2. DynamoDB Verification

After rent payment or maintenance request:
- Show AWS Console
- Query DynamoDB table
- Verify record created
- Show it's not just agent response

### 3. Connect Case Creation

After escalation:
- Show Connect Cases console
- Find newly created case
- Verify includes:
  - Tenant name
  - Intent
  - Escalation reason

## Continuous Testing

### Regression Testing

After any fix:
```bash
python run-tests.py --all --tag regression
```

### Smoke Tests

Quick validation (5 key tests):
```bash
python run-tests.py --smoke
```

Includes:
- TC001: Routine payment
- TC004: RAG policy question
- TC006: Emergency escalation
- TC008: Denied topic
- TC011: Verification failure

## Cost Tracking During Tests

### Monitor Token Usage

```bash
curl YOUR_AGENT_ENDPOINT/metrics
```

Expected output:
```json
{
  "total_input_tokens": 15420,
  "total_output_tokens": 8936,
  "total_cost_usd": 0.0234,
  "total_calls": 20,
  "avg_cost_per_call": 0.00117
}
```

### Estimate Test Suite Cost

20 tests × ~$0.00117/test = **~$0.02-0.03 per full test run**

Plus:
- Connect: ~$0.018/min × 60 min = **~$1.08**
- Lambda: Minimal (< $0.10)
- DynamoDB: Minimal (< $0.05)

**Total per test run**: ~$1.20-$1.50

## Test Environment Cleanup

### After Testing

```bash
# Stop EC2
aws ec2 stop-instances --instance-ids $(terraform output -raw vector_db_instance_id)

# Clear test call logs (optional)
python cleanup-test-data.py --keep-seed
```

## Troubleshooting Tests

### Test Hangs

- Check Connect queue availability
- Verify agent runtime responding
- Check Lambda timeouts

### Verification Failures

- Confirm seed data present
- Check DynamoDB table names
- Verify IAM permissions

### RAG Not Working

- Confirm Qdrant running
- Check vector DB has indexed docs
- Verify embedding service available

### Guardrails Not Blocking

- Confirm guardrail enabled
- Check guardrail linked to agent
- Verify system prompt includes rules

## Next Steps

After completing tests:
1. Document pass rate
2. Analyze failures
3. Implement one fix
4. Re-run affected tests
5. Generate final report
6. Capture AWS Cost Explorer screenshot
7. Prepare submission

---

**Target**: 85%+ pass rate with thorough failure analysis.
