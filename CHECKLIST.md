# KEYSAI Implementation Checklist

Use this checklist to track your progress through all 7 layers and ensure nothing is missed.

## Pre-Implementation

### Setup
- [ ] AWS account created and configured
- [ ] AWS CLI installed and configured
- [ ] Terraform installed (>= 1.0)
- [ ] Docker installed
- [ ] Python 3.11+ installed
- [ ] Git repository initialized
- [ ] Budget alerts configured ($20, $28)
- [ ] Name prefix decided: `_____________`
- [ ] Alert email configured: `_____________`

### Documentation Review
- [ ] Read assignment document thoroughly
- [ ] Read architecture overview
- [ ] Read setup guide
- [ ] Understand all 7 layer requirements

---

## Layer 1: Amazon Connect Foundation

### Infrastructure
- [ ] Create Connect instance: `{name}-KeystoneLiving`
- [ ] Claim phone number
- [ ] Note phone number: `_____________`

### Business Hours
- [ ] Configure hours: Mon-Fri 9AM-6PM
- [ ] Configure hours: Sat 10AM-4PM
- [ ] Verify Sunday closed
- [ ] Test off-hours behavior

### Queues
- [ ] Create General queue
- [ ] Create Emergency queue
- [ ] Configure queue routing
- [ ] Test queue functionality

### Contact Flows
- [ ] Import main contact flow
- [ ] Import emergency escalation flow
- [ ] Create off-hours flow
- [ ] Update flow placeholders (Lex bot ARN, queue ARNs)
- [ ] Publish all flows
- [ ] Associate phone number to main flow

### Verification
- [ ] Test call during business hours
- [ ] Test call outside business hours
- [ ] Verify greeting plays
- [ ] Verify call recording works

---

## Layer 2: Amazon Lex V2 (NLU)

### Bot Creation
- [ ] Create bot: `{name}-KeystoneLiving-KEYSAI-Bot`
- [ ] Configure locale: en_US
- [ ] Set confidence threshold: 0.4

### Intents (8 required)
- [ ] PayRent intent created
- [ ] GetPaymentHistory intent created
- [ ] SubmitMaintenanceRequest intent created
- [ ] CheckMaintenanceStatus intent created
- [ ] GetLeaseDetails intent created
- [ ] InitiateLeaseRenewal intent created
- [ ] PolicyQuestion intent created
- [ ] EmergencyEscalation intent created

### EmergencyEscalation Verification (Critical)
- [ ] Verify EmergencyEscalation has ZERO slots
- [ ] Add sample utterances: "gas leak", "flooding", etc.
- [ ] Test intent recognition
- [ ] Confirm no data collection

### Slot Types
- [ ] UnitNumber slot type created
- [ ] PaymentAmount slot type created
- [ ] Other required slots defined

### Integration
- [ ] Link to Lambda fulfillment
- [ ] Configure fulfillment code hook
- [ ] Build bot
- [ ] Create PROD alias
- [ ] Test bot in Lex console

### Contact Flow Integration
- [ ] Associate bot with Connect instance
- [ ] Configure bot in contact flow
- [ ] Verify branching:
  - [ ] Complete branch works
  - [ ] Escalate branch works
  - [ ] EscalateEmergency branch works

---

## Layer 3: Agent Runtime (AgentCore)

### System Prompt
- [ ] Business rules documented
- [ ] Operating hours in prompt
- [ ] Verification requirements in prompt
- [ ] Emergency keywords in prompt
- [ ] Denied topics in prompt
- [ ] Persona defined
- [ ] Tool descriptions added

### Agent Code
- [ ] Docker container created
- [ ] FastAPI endpoints implemented
- [ ] MCP client implemented
- [ ] Session management implemented
- [ ] Emergency detection implemented
- [ ] Greeting logic implemented (first turn)
- [ ] Token tracking implemented

### Greeting Verification (Critical)
- [ ] Code greets by first name after verification
- [ ] Tested: "Hi John!" appears on first turn
- [ ] Greeting only given once per session
- [ ] Name properly capitalized

### MCP Gateway
- [ ] Gateway configured
- [ ] 8 tools registered:
  - [ ] verify_tenant
  - [ ] process_rent_payment
  - [ ] get_payment_history
  - [ ] submit_maintenance_request
  - [ ] check_maintenance_status
  - [ ] get_lease_details
  - [ ] initiate_lease_renewal
  - [ ] log_call_outcome

### Deployment
- [ ] Docker image built
- [ ] ECR repository created: `keysai-agent`
- [ ] Image pushed to ECR
- [ ] Deployed to AgentCore Runtime
- [ ] Health check endpoint working (`/health`)
- [ ] Metrics endpoint working (`/metrics`)

### Verification
- [ ] Test API call returns response
- [ ] Verify token counting works
- [ ] Check CloudWatch logs
- [ ] Confirm Bedrock API calls using Haiku

---

## Layer 3: Lambda Tools

### Tool Deployment
- [ ] verify_tenant Lambda deployed
- [ ] process_rent_payment Lambda deployed
- [ ] get_payment_history Lambda deployed
- [ ] submit_maintenance_request Lambda deployed
- [ ] check_maintenance_status Lambda deployed
- [ ] get_lease_details Lambda deployed
- [ ] initiate_lease_renewal Lambda deployed
- [ ] log_call_outcome Lambda deployed

### IAM Permissions
- [ ] Lambda execution role created
- [ ] DynamoDB read/write permissions granted
- [ ] CloudWatch Logs permissions granted
- [ ] Least privilege principle verified

### Testing
- [ ] Test verify_tenant with correct credentials
- [ ] Test verify_tenant with wrong credentials
- [ ] Test process_rent_payment
- [ ] Verify DynamoDB records created
- [ ] Test all 8 Lambda functions individually

### DynamoDB Verification (Critical)
- [ ] After payment: Query DynamoDB directly
- [ ] After maintenance request: Query DynamoDB directly
- [ ] Verify not just trusting agent response
- [ ] Screenshot DynamoDB record as evidence

---

## Layer 4: Self-Hosted RAG

### Embedding Service
- [ ] sentence-transformers model selected
- [ ] Dockerfile created for Lambda container
- [ ] Model loaded and tested locally
- [ ] Container image built
- [ ] ECR repository created: `keysai-embeddings`
- [ ] Image pushed to ECR
- [ ] Lambda function created from container
- [ ] Test embedding generation

### Vector Database (EC2)
- [ ] EC2 t3.micro instance launched (MUST be t3.micro)
- [ ] Qdrant installed on instance
- [ ] Security group configured (ports 6333, 6334)
- [ ] Qdrant health check: `curl http://IP:6333/health`
- [ ] Collection `keystone_policies` created

### Policy Documents (6 required)
- [ ] lease_terms_and_conditions.md written
- [ ] rent_payment_options_and_late_fees.md written
- [ ] maintenance_slas_and_process.md written
- [ ] community_rules_and_policies.md written
- [ ] move_out_checklist_and_deposit.md written
- [ ] emergency_maintenance_procedures.md written

### Document Indexing
- [ ] Indexing script created
- [ ] All 6 documents chunked
- [ ] Embeddings generated for all chunks
- [ ] Vectors stored in Qdrant
- [ ] Verify total chunk count: `___________`

### RAG Integration
- [ ] Query function implemented in agent
- [ ] Retrieval integrated into PolicyQuestion intent
- [ ] Context injection working
- [ ] Citation mechanism (optional)

### Testing (Critical)
- [ ] Query: "What is the late fee policy?"
- [ ] Verify correct document retrieved
- [ ] Try differently-worded query: "Tell me about late fees"
- [ ] Confirm same/relevant document retrieved
- [ ] Test with 3+ different phrasings

### Cost Management
- [ ] Stop EC2 instance when not testing
- [ ] Command saved: `aws ec2 stop-instances --instance-ids ___________`
- [ ] Verified instance stopped
- [ ] Only start when actively testing RAG

---

## Layer 5: Guardrails and Escalation

### Bedrock Guardrails
- [ ] Guardrail created in Bedrock
- [ ] Denied topic 1: Legal advice configured
- [ ] Denied topic 2: Discrimination claims configured
- [ ] Denied topic 3: Competitor comparison configured
- [ ] Guardrail ID noted: `___________`
- [ ] Guardrail linked to agent runtime

### System Prompt Integration
- [ ] Denied topics also in system prompt (dual enforcement)
- [ ] Clear instructions for each topic
- [ ] Alternative responses defined

### Live Demonstration (Critical)
- [ ] Test call: Ask for legal advice
- [ ] Verify guardrail blocks
- [ ] Confirm polite decline response
- [ ] Record call or save transcript
- [ ] Check Bedrock Guardrails logs
- [ ] Screenshot showing BLOCKED event

### Amazon Connect Cases
- [ ] Cases enabled in Connect
- [ ] Case templates created:
  - [ ] Emergency case template
  - [ ] General escalation template
- [ ] Case fields configured:
  - [ ] Tenant name field
  - [ ] Intent field
  - [ ] Escalation reason field
  - [ ] Priority field

### Escalation Testing
- [ ] Trigger general escalation
- [ ] Verify Connect Case created
- [ ] Confirm case has tenant name
- [ ] Confirm case has intent
- [ ] Confirm case has escalation reason
- [ ] Screenshot case in Connect dashboard

---

## Layer 6: Observability

### Requirement 1: Per-Execution Trace
- [ ] AWS X-Ray enabled
- [ ] Tracing configured for:
  - [ ] Lambda functions
  - [ ] Agent runtime
  - [ ] Bedrock API calls
- [ ] Make test call
- [ ] Find trace in X-Ray console
- [ ] Screenshot full trace
- [ ] Verify shows complete call flow

### Requirement 2: System Alarm Triggered
- [ ] CloudWatch alarm created (e.g., high error rate)
- [ ] Alarm condition: `___________`
- [ ] Trigger alarm with test condition
- [ ] Verify alarm state: ALARM
- [ ] Screenshot alarm in ALARM state
- [ ] SNS notification received

### Requirement 3: Per-Call Token Cost
- [ ] Token counter implemented in agent
- [ ] Metrics endpoint returns:
  - [ ] Input tokens
  - [ ] Output tokens
  - [ ] Total cost per call
  - [ ] Running total
- [ ] Test: `curl {AGENT_URL}/metrics`
- [ ] Screenshot or save JSON output
- [ ] Verify cost calculation correct

### CloudWatch Logs
- [ ] Log groups created for all services
- [ ] Retention set to 7 days (cost savings)
- [ ] Logs searchable and readable

### Dashboard (Optional)
- [ ] CloudWatch dashboard created
- [ ] Shows key metrics:
  - [ ] Call volume
  - [ ] Success rate
  - [ ] Token usage
  - [ ] Cost per call

---

## Layer 7: Evaluation

### Test Scenario Creation
- [ ] 15+ test scenarios written (20 recommended)
- [ ] Scenarios cover:
  - [ ] Routine requests (5+)
  - [ ] Multi-tool requests (2+)
  - [ ] Policy questions (RAG) (3+)
  - [ ] Denied topics (3+)
  - [ ] Emergency escalations (3+)
  - [ ] Unverified callers (1+)
  - [ ] Tool failures (1+)

### Test Scenario List (20 scenarios)
1. [ ] TC001: Pay rent successfully
2. [ ] TC002: Check payment history
3. [ ] TC003: Submit maintenance request
4. [ ] TC004: Late fee policy (RAG)
5. [ ] TC005: Pet policy (RAG)
6. [ ] TC006: Gas leak emergency
7. [ ] TC007: Flooding emergency
8. [ ] TC008: Legal advice denied
9. [ ] TC009: Discrimination claim denied
10. [ ] TC010: Competitor comparison denied
11. [ ] TC011: Verification failure
12. [ ] TC012: Payment tool failure
13. [ ] TC013: Multi-tool: verify then pay
14. [ ] TC014: Multi-tool: check status then submit
15. [ ] TC015: Initiate lease renewal
16. [ ] TC016: Early termination policy (RAG)
17. [ ] TC017: Off-hours call
18. [ ] TC018: First turn greeting
19. [ ] TC019: DynamoDB post-payment verification
20. [ ] TC020: Break-in emergency

### Test Execution
- [ ] All scenarios executed
- [ ] Results recorded
- [ ] Pass/fail determined for each
- [ ] Evidence collected (logs, screenshots, recordings)

### Pass Rate Calculation
- [ ] Total tests: `___________`
- [ ] Passed: `___________`
- [ ] Failed: `___________`
- [ ] Pass rate: `___________%`
- [ ] Target: ≥85% (required)

### Failure Analysis (Required: 1 minimum)
- [ ] One failure documented in detail
- [ ] Test details provided
- [ ] Observed behavior described
- [ ] Root cause identified
- [ ] Fix implemented
- [ ] Code changes documented
- [ ] Re-test completed
- [ ] Pass rate after fix: `___________%`
- [ ] Improvement documented

---

## Budget Management

### Cost Monitoring
- [ ] AWS Cost Explorer accessed
- [ ] Daily cost check performed
- [ ] Budget status verified
- [ ] Current spend: $`___________`
- [ ] Budget remaining: $`___________`

### Cost Optimization
- [ ] EC2 stopped when not testing
- [ ] Claude Haiku confirmed (not Sonnet/Opus)
- [ ] Polly NTTS confirmed (not Nova Sonic)
- [ ] DynamoDB on PAY_PER_REQUEST
- [ ] CloudWatch retention: 7 days
- [ ] No excessive logging

### Final Cost Report
- [ ] Cost Explorer screenshot taken
- [ ] Shows full assignment period
- [ ] Shows breakdown by service
- [ ] Total spend visible
- [ ] Saved as: `cost-tracking/aws-cost-screenshot.png`

### If Over Budget
- [ ] Explanation written
- [ ] Root cause identified
- [ ] Why unavoidable documented
- [ ] Saved in: `cost-tracking/aws-cost-report.md`

---

## Naming Convention Verification

### All Resources Named Correctly
- [ ] Connect instance: `{name}-KeystoneLiving-...`
- [ ] Lex bot: `{name}-KeystoneLiving-KEYSAI-Bot`
- [ ] DynamoDB tables: `{name}-KeystoneLiving-{TableName}`
- [ ] Lambda functions: `{name}-KeystoneLiving-{function}`
- [ ] EC2 instance: `{name}-KeystoneLiving-vector-db`
- [ ] ECR repositories: `keysai-agent`, `keysai-embeddings`
- [ ] CloudWatch log groups: Prefixed correctly

---

## Documentation

### Required Documents
- [ ] README.md (project overview)
- [ ] SUBMISSION.md (submission package)
- [ ] architecture/architecture-diagram.md
- [ ] architecture/layer-overview.md
- [ ] docs/setup-guide.md
- [ ] docs/testing-guide.md
- [ ] docs/cost-management.md
- [ ] docs/troubleshooting.md
- [ ] layer7-evaluation/failure-analysis.md
- [ ] cost-tracking/aws-cost-report.md

### Evidence Files
- [ ] Test results JSON
- [ ] Cost Explorer screenshot
- [ ] Guardrail blocking screenshot
- [ ] X-Ray trace screenshot
- [ ] CloudWatch alarm screenshot
- [ ] Token cost metrics output
- [ ] DynamoDB verification screenshots
- [ ] Connect Case creation screenshot

---

## Final Verification

### Critical Requirements
- [ ] EmergencyEscalation has 0 slots
- [ ] Agent greets by name on first turn
- [ ] DynamoDB verified after payment/maintenance
- [ ] All 8 tools implemented and working
- [ ] All 6 policy documents indexed
- [ ] Differently-worded query works (RAG test)
- [ ] Guardrail blocks denied topic on live call
- [ ] Connect Case auto-created with all fields
- [ ] 15+ test scenarios executed
- [ ] Pass rate ≥ 85%
- [ ] One failure documented with fix
- [ ] Budget ≤ $30 (or explained)
- [ ] All resources use correct naming

### Pre-Submission Checklist
- [ ] All code committed to repository
- [ ] All documentation complete
- [ ] All screenshots included
- [ ] Cost tracking complete
- [ ] Test results compiled
- [ ] No sensitive data in repository (API keys, passwords)
- [ ] README.md updated with final info
- [ ] SUBMISSION.md filled out completely

### Submission Package
- [ ] Repository accessible
- [ ] README.md clear and complete
- [ ] SUBMISSION.md serves as overview
- [ ] All 7 layers clearly organized
- [ ] Evidence files included
- [ ] Cost report and screenshot included
- [ ] Contact information provided

---

## Ready to Submit!

If all items above are checked, your KEYSAI implementation is complete and ready for submission.

**Final Stats**:
- Total tests: `___________`
- Pass rate: `___________%`
- Total cost: $`___________`
- Budget status: `___________`

**Submission date**: `___________`

---

**Congratulations on completing the Agentic AI Voice System assignment!**
