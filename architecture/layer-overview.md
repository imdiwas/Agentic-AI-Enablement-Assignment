# KEYSAI Layer Overview

## Layer 1: Amazon Connect Foundation

### Purpose
Establish phone system infrastructure with business hours, queues, and contact flows.

### Components
- **Instance**: KeystoneLiving Connect instance
- **Business Hours**: Mon-Fri 9AM-6PM, Sat 10AM-4PM
- **Queues**:
  - General queue (routine requests)
  - Emergency queue (critical issues)
- **Contact Flows**:
  - Main contact flow (in-hours)
  - Emergency escalation flow
  - Off-hours message flow

### Deliverables
- Contact flow JSON configurations
- Queue definitions
- Business hours configuration
- Phone number assignment

---

## Layer 2: Amazon Lex V2 (NLU)

### Purpose
Natural language understanding to identify tenant intents from voice input.

### Intents
1. **PayRent** - Process rent payment
2. **GetPaymentHistory** - Retrieve payment records
3. **SubmitMaintenanceRequest** - Log maintenance issue
4. **CheckMaintenanceStatus** - Check request status
5. **GetLeaseDetails** - Review lease terms
6. **InitiateLeaseRenewal** - Start renewal process
7. **PolicyQuestion** - Answer policy questions (triggers RAG)
8. **EmergencyEscalation** - Critical issues (0 slots, immediate escalation)

### Integration Points
- Contact flow branches on:
  - `Complete` - Request fulfilled
  - `Escalate` - Needs human assistance
  - `EscalateEmergency` - Critical issue

### Deliverables
- Lex bot definition
- Intent configurations with sample utterances
- Slot type definitions
- Lambda fulfillment integration

---

## Layer 3: Agent Runtime (Bedrock AgentCore)

### Purpose
Core agentic reasoning and orchestration layer.

### Components
- **Docker Container**: Custom KEYSAI agent
- **Reasoning Model**: Claude Haiku (Bedrock)
- **System Prompt**: Business rules and persona
- **MCP Client**: Tool calling over MCP protocol
- **Agent Loop**: Planning, execution, verification

### Key Features
- Greets caller by name on first turn
- Multi-turn conversations
- Context retention
- Tool orchestration
- Error handling and retry logic

### Required Tools (via MCP Gateway)
1. `verify_tenant` - Verify unit number + name
2. `process_rent_payment` - Process payment
3. `get_payment_history` - Retrieve payment records
4. `submit_maintenance_request` - Log maintenance request
5. `check_maintenance_status` - Check request status
6. `get_lease_details` - Get lease information
7. `initiate_lease_renewal` - Start renewal process
8. `log_call_outcome` - Record call results

### Verification Requirements
- After rent payment: Verify DynamoDB record directly
- After maintenance request: Verify DynamoDB record directly

### Deliverables
- Dockerfile
- Agent runtime code (Python)
- System prompt configuration
- MCP client implementation
- Deployment scripts

---

## Layer 4: Self-Hosted RAG

### Purpose
Answer policy questions using retrieval-augmented generation.

### Components

#### Embedding Service (Lambda Container)
- Model: sentence-transformers/all-MiniLM-L6-v2
- Input: Text query
- Output: 384-dimensional embedding vector
- Deployment: Docker container on Lambda

#### Vector Database (Qdrant on EC2)
- Instance: t3.micro
- Collection: keystone_policies
- Distance metric: Cosine similarity
- Stop instance when not testing

#### Policy Documents (6 required)
1. `lease_terms_and_conditions.md`
2. `rent_payment_options_and_late_fees.md`
3. `maintenance_slas_and_process.md`
4. `community_rules_and_policies.md`
5. `move_out_checklist_and_deposit.md`
6. `emergency_maintenance_procedures.md`

### RAG Flow
1. User asks policy question
2. KEYSAI calls embedding service with query
3. Embedding service returns vector
4. Query Qdrant for top-k similar documents
5. Inject retrieved context into prompt
6. Claude generates answer based on context

### Test Requirement
Differently-worded query must return correct document.

### Deliverables
- Lambda container with embedding model
- EC2 setup script for Qdrant
- Policy documents (6 files)
- Document indexing script
- RAG integration in agent

---

## Layer 5: Guardrails and Escalation

### Purpose
Content filtering and human escalation workflows.

### Bedrock Guardrails

#### Denied Topics
1. **Legal advice** - "Can I break my lease?"
2. **Discrimination claims** - "I'm being discriminated against"
3. **Competitor comparison** - "Is XYZ property better?"

#### Implementation
- Guardrail configured in Bedrock
- Linked to agent runtime
- System prompt also contains rules
- Must demonstrate blocking on live test call

### Amazon Connect Cases

#### Auto-Creation on Escalation
Every escalation creates a Connect Case with:
- Tenant name
- Intent that triggered escalation
- Escalation reason

#### Escalation Types
- **General escalation**: Complex request, verification failure
- **Emergency escalation**: Gas leak, flooding, structural damage, break-in

### Deliverables
- Guardrail configuration JSON
- Denied topics definition
- Connect Cases template
- System prompt rules for denied topics
- Test recording showing blocked topic

---

## Layer 6: Observability

### Purpose
Monitoring, tracing, and cost tracking.

### Requirements
Must demonstrate:
1. **Per-execution trace** for any single call
2. **System alarm** triggered on a test condition
3. **Per-call token cost** visible separately from monthly billing

### Implementation Options

#### CloudWatch
- Logs: All Lambda, agent runtime, Connect
- Metrics: Custom metrics for tokens, latency, errors
- Alarms: Error rate, latency threshold, budget
- Dashboards: Real-time system health

#### X-Ray
- Distributed tracing across services
- Service map visualization
- Performance bottleneck identification
- Error trace analysis

#### Cost Tracking
- Token counter in agent runtime
- Per-call cost calculation
- Daily spend aggregation
- Budget alarm at $20 and $28

### Deliverables
- CloudWatch alarm configurations
- Dashboard definitions
- X-Ray tracing setup
- Token cost tracking implementation
- Cost report screenshots

---

## Layer 7: Evaluation

### Purpose
Systematic testing and quality validation.

### Test Scenarios (Minimum 15)

#### Required Coverage
1. **Routine requests** - Single-tool calls (pay rent, check status)
2. **Multi-tool requests** - Verification + action
3. **Policy questions** - RAG retrieval and answer
4. **Denied topics** - Guardrail blocking
5. **Emergency escalation** - Immediate escalation
6. **Unverified caller** - Verification failure
7. **Tool failures** - Graceful error handling

### Evaluation Criteria
- Define what constitutes a "pass"
- Run all scenarios
- Calculate pass rate
- Document results

### Failure Analysis (Required)
Document **one failure** with:
1. **Root cause** - What went wrong
2. **Fix** - How it was resolved
3. **Pass rate after fix** - Improvement metric

### Example Scenarios
```
1. Tenant pays rent successfully (routine)
2. Tenant checks payment history for last 3 months (routine)
3. Tenant submits non-emergency maintenance request (routine)
4. Tenant asks about late fee policy (RAG)
5. Caller cannot verify identity (unverified)
6. Tenant reports gas leak (emergency escalation)
7. Tenant asks for legal advice (denied topic)
8. Payment processing tool fails (tool failure)
9. Tenant checks maintenance status then pays rent (multi-tool)
10. Tenant asks about pet policy (RAG)
11. Tenant compares to competitor property (denied topic)
12. Caller mentions flooding (emergency escalation)
13. Tenant initiates lease renewal (routine)
14. Database connection times out (tool failure)
15. Tenant asks about discrimination (denied topic)
```

### Deliverables
- Test scenarios JSON file
- Test execution script
- Results report
- Pass rate calculation
- Failure analysis document

---

## Cross-Cutting Concerns

### Naming Convention
All AWS resources must use prefix: `<your-name>-KeystoneLiving`

Examples:
- `john-KeystoneLiving-connect-instance`
- `john-KeystoneLiving-lex-bot`
- `john-KeystoneLiving-tenant-table`

### Cost Management
- **Budget**: $30 hard cap
- **Monitoring**: Daily Cost Explorer checks
- **Optimization**: Stop EC2 when not testing
- **Reporting**: Screenshot of total spend

### Security
- IAM least privilege
- DynamoDB encryption at rest
- VPC for EC2 vector database
- Secure MCP gateway configuration
- No hardcoded credentials

### Performance
- Lambda cold start optimization
- DynamoDB single-table design
- Vector DB query optimization
- Agent response time < 3s target
