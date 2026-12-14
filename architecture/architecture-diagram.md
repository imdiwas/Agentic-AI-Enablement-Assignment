# KEYSAI Architecture Diagram

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                           TENANT CALLER                              │
└───────────────────────────────┬─────────────────────────────────────┘
                                │ Phone Call
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      LAYER 1: AMAZON CONNECT                         │
│  ┌────────────────┐  ┌──────────────┐  ┌───────────────────┐      │
│  │ Business Hours │  │   Queues     │  │  Contact Flows    │      │
│  │   Mon-Fri      │  │  - General   │  │  - Main Flow      │      │
│  │   9AM-6PM      │  │  - Emergency │  │  - Emergency Flow │      │
│  │   Sat 10AM-4PM │  │              │  │  - Off-Hours      │      │
│  └────────────────┘  └──────────────┘  └───────────────────┘      │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      LAYER 2: AMAZON LEX V2                          │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │ Intents:                                                      │  │
│  │  • PayRent               • CheckMaintenanceStatus            │  │
│  │  • GetPaymentHistory     • GetLeaseDetails                   │  │
│  │  • SubmitMaintenanceReq  • InitiateLeaseRenewal             │  │
│  │  • PolicyQuestion        • EmergencyEscalation (0 slots)    │  │
│  └──────────────────────────────────────────────────────────────┘  │
└───────────────────────────────┬─────────────────────────────────────┘
                                │ Fulfillment
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│          LAYER 3: BEDROCK AGENTCORE RUNTIME (Docker)                │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                      KEYSAI AGENT                            │  │
│  │  ┌────────────────┐  ┌──────────────┐  ┌────────────────┐  │  │
│  │  │ System Prompt  │  │  Agent Loop  │  │ MCP Client     │  │  │
│  │  │  - Rules       │  │  - Planning  │  │  - Tool Calls  │  │  │
│  │  │  - Persona     │  │  - Reasoning │  │  - Response    │  │  │
│  │  │  - Constraints │  │  - Memory    │  │    Handling    │  │  │
│  │  └────────────────┘  └──────────────┘  └────────────────┘  │  │
│  │                                                              │  │
│  │  Reasoning Model: Claude Haiku (Bedrock)                    │  │
│  └──────────────────────────────┬───────────────────────────────┘  │
└─────────────────────────────────┼───────────────────────────────────┘
                                  │ MCP Protocol
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│          BEDROCK AGENTCORE GATEWAY (MCP Server)                     │
│  Routes tool calls to Lambda functions                              │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    LAYER 3: AWS LAMBDA TOOLS                         │
│  ┌────────────────────┐  ┌────────────────────┐  ┌──────────────┐ │
│  │ verify_tenant      │  │ process_rent_pmt   │  │ get_pmt_hist │ │
│  └────────────────────┘  └────────────────────┘  └──────────────┘ │
│  ┌────────────────────┐  ┌────────────────────┐  ┌──────────────┐ │
│  │ submit_maint_req   │  │ check_maint_status │  │ get_lease_det│ │
│  └────────────────────┘  └────────────────────┘  └──────────────┘ │
│  ┌────────────────────┐  ┌────────────────────┐                   │
│  │ initiate_renewal   │  │ log_call_outcome   │                   │
│  └────────────────────┘  └────────────────────┘                   │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    STATE: AMAZON DYNAMODB                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────┐ │
│  │   Tenants    │  │   Payments   │  │  Maintenance Requests    │ │
│  └──────────────┘  └──────────────┘  └──────────────────────────┘ │
│  ┌──────────────┐  ┌──────────────┐                               │
│  │    Leases    │  │  Call Logs   │                               │
│  └──────────────┘  └──────────────┘                               │
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│                    LAYER 4: SELF-HOSTED RAG                          │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │   EMBEDDING SERVICE (Lambda Container)                     │    │
│  │   Model: sentence-transformers/all-MiniLM-L6-v2           │    │
│  └────────────────────────────┬───────────────────────────────┘    │
│                               │                                     │
│                               ▼                                     │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │   VECTOR DATABASE (Qdrant on EC2 t3.micro)                │    │
│  │   Collections: keystone_policies                           │    │
│  │   Documents:                                               │    │
│  │   • lease_terms_and_conditions                            │    │
│  │   • rent_payment_options_and_late_fees                    │    │
│  │   • maintenance_slas_and_process                          │    │
│  │   • community_rules_and_policies                          │    │
│  │   • move_out_checklist_and_deposit                        │    │
│  │   • emergency_maintenance_procedures                      │    │
│  └────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│          LAYER 5: GUARDRAILS & ESCALATION                           │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │   BEDROCK GUARDRAILS                                       │    │
│  │   Denied Topics:                                           │    │
│  │   • Legal advice                                           │    │
│  │   • Discrimination claims                                  │    │
│  │   • Competitor comparison                                  │    │
│  └────────────────────────────────────────────────────────────┘    │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │   AMAZON CONNECT CASES                                     │    │
│  │   Auto-created on escalation with:                         │    │
│  │   • Tenant name  • Intent  • Escalation reason            │    │
│  └────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│          LAYER 6: OBSERVABILITY                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────┐ │
│  │  CloudWatch  │  │   X-Ray      │  │  Token Cost Tracking     │ │
│  │  - Logs      │  │  - Traces    │  │  - Per-call metrics      │ │
│  │  - Metrics   │  │  - Service   │  │  - Cost breakdown        │ │
│  │  - Alarms    │  │    Map       │  │  - Budget monitoring     │ │
│  └──────────────┘  └──────────────┘  └──────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│          LAYER 7: EVALUATION                                         │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │   TEST SCENARIOS (15+)                                     │    │
│  │   • Routine requests    • Policy questions (RAG)          │    │
│  │   • Multi-tool calls    • Denied topics                   │    │
│  │   • Emergency escalate  • Unverified callers              │    │
│  │   • Tool failures       • Pass/Fail analysis              │    │
│  └────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘
```

## Data Flow: Typical Request

1. **Caller dials** → Amazon Connect answers
2. **Business hours check** → Routes to appropriate flow
3. **Lex intent recognition** → Identifies tenant request
4. **AgentCore Runtime** → KEYSAI agent receives intent
5. **Verification** → Calls verify_tenant tool via MCP Gateway
6. **Tool execution** → Lambda queries DynamoDB
7. **Action** → Appropriate Lambda tool(s) called
8. **RAG (if needed)** → Query vector DB for policy info
9. **Guardrails** → Check for denied topics
10. **Response** → Polly NTTS converts to speech
11. **Logging** → CloudWatch + X-Ray tracing
12. **Call outcome** → Logged to DynamoDB

## Emergency Escalation Flow

```
Caller mentions: "gas leak" | "flooding" | "structural damage" | "break-in"
        ↓
Lex EmergencyEscalation intent (0 slots)
        ↓
Contact Flow: EscalateEmergency branch
        ↓
Connect Case auto-created
        ↓
Transfer to emergency queue
```

## Cost Optimization Points

1. **Claude Haiku** - Lowest-cost reasoning model
2. **Polly NTTS** - Lowest-cost TTS (not Neural)
3. **t3.micro EC2** - Minimal instance size
4. **Self-hosted embeddings** - Avoid Titan costs
5. **Self-hosted vector DB** - Avoid OpenSearch costs
6. **Stop EC2 when idle** - Only run during testing
7. **Lambda optimization** - Minimal memory, fast execution
8. **DynamoDB on-demand** - Pay per request

## Security & Compliance

- Tenant verification before account actions
- PII encryption in DynamoDB
- IAM least privilege
- VPC for EC2 vector DB
- CloudWatch logs retention policy
- Guardrails for content filtering
