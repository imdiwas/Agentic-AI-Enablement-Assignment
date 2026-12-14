# **Assignment: Agentic AI Voice System — Keystone Living** 

**Workshop:** Agentic AI Enablement **Domain:** Property Management / Tenant Services **Company:** Keystone Living — a residential property management company **AI Persona:** KEYSAI 

## **Business Problem Statement** 

**Keystone Living currently handles tenant support entirely through phone calls answered by its property managers. This creates long wait times, puts pressure on staff, and makes it difficult to respond quickly to urgent situations.** 

Keystone Living wants to build an **AI voice agent that can handle common tenant requests over the phone without staff involvement.** The agent handles tenant requests for: pay rent, review payment history, log or track a maintenance request, check lease terms, start a lease renewal, and answer common policy questions. 

The agent must follow Keystone Living's operating hours: **Monday to Friday, 9:00 AM to 6:00 PM, and Saturday, 10:00 AM to 4:00 PM.** Before taking any account action, it must **verify the tenant using their unit number and full name.** If the caller mentions **a gas leak, flooding, structural damage, or a break-in, the agent must escalate immediately without asking for or collecting additional information.** 

The goal is to build a reliable voice-based solution that can **autonomously handle routine tenant requests while enforcing these business and safety rules.** The technical architecture and implementation approach are yours to decide within the stack and constraints provided below. 

## **Budget Cap: $30** 

This assignment has a **hard AWS budget limit of $30** . You are responsible for monitoring and managing the resources you use throughout the implementation. 

Before submitting the assignment, provide a **Cost Explorer screenshot showing the total AWS spend** . If the spend exceeds $30, include a short written explanation of what caused the additional cost and why it could not be avoided. 

To keep costs under control, **stop the Services whenever you are not actively testing** . Use **Claude Haiku as the default reasoning model** . If you choose a larger model, document the reason for doing so. 

## **Stack Requirements** 

### **Use these services if your domain requires them. If a service does not apply to your use case, you may skip it — but document why.** 

|Component|Required|
|---|---|
|Phone system|Amazon Connect|
|NLU|Amazon Lex V2|
|Agent runtime|Amazon Bedrock AgentCore Runtime|
|Reasoning model|Claude Haiku (default).<br>Runs inside your AgentCore Runtime<br>container.<br>If you choose a different model, document the<br>reason.|
|TTS model|One separate model for voice output.<br>Use Amazon Polly NTTS. It is the lowest-cost<br>option. Nova Sonic is permitted only with a<br>written justification in your submission.<br>Must be a different model from the reasoning<br>model.|
|Tools|AWS Lambda|
|Tool access|Amazon Bedrock AgentCore Gateway (MCP).<br>Your agent reaches its Lambda tools through<br>the Gateway.|
|State|Amazon DynamoDB|
|Embedding model|Self-hosted open-source model via Lambda<br>container image (sentence-transformers,<br>BGE, E5, or similar). The model must run in a<br>container you build and own.|
|Vector database|Self-hosted on EC2 t3.micro (Qdrant,<br>Chroma, Weaviate, or Milvus). Use t3.micro<br>only. Stop the instance when not actively<br>testing.|
|Guardrails|Amazon Bedrock Guardrails|
|Escalation|Amazon Connect Cases|



### **Prohibited.** 

|Not allowed|Why|
|---|---|
|Q in Connect AI Agent|Runtime replaces this|
|Amazon Titan Embeddings|Self-host your embedding model|
|Amazon OpenSearch|Self-host your vector database|
|S3/Knowledge Base|Your vector DB replaces this entirely|
|Same model for reasoning and TTS|Two distinct models are required|



## **Layers** 

#### **Layer 1 — Amazon Connect Foundation** 

- Set up the Keystone Living phone system with business hours, two queues (general and emergency), and a contact flow. 

- Off-hours calls must be handled gracefully. 

- All resource names must use a <your-name>-KeystoneLiving prefix. 

#### **Layer 2 — NLU (Amazon Lex V2)** 

- Build the Lex bot with intents for all tenant actions. 

- EmergencyEscalation must have zero slots. 

- The contact flow branches on Complete, Escalate, and EscalateEmergency. 

#### **Layer 3 — Agent Runtime (AgentCore Runtime)** 

- Build the KEYSAI agent as a Docker image and deploy it to AgentCore Runtime 

- The agent loop, system prompt, and tool calling logic all live in your container code. 

- Expose your Lambda tools through AgentCore Gateway. The agent calls them over MCP from your container code. 

- KEYSAI must greet the caller by name on the first turn 

- After any rent payment or maintenance request, verify the DynamoDB record directly, not from KEYSAI's response. 

**Required tools** : verify_tenant, process_rent_payment, get_payment_history, submit_maintenance_request, check_maintenance_status, get_lease_details, initiate_lease_renewal, log_call_outcome 

#### **Layer 4 — Self-Hosted RAG** 

- Host your vector database on EC2 t3.micro. Deploy your embedding model as a Lambda container image. 

- Index the six Keystone Living policy documents using your model. 

- Wire retrieval into the agent. 

- A differently-worded query must return the correct document. 

**Required documents:** lease_terms_and_conditions, rent_payment_options_and_late_fees, maintenance_slas_and_process, community_rules_and_policies, 

move_out_checklist_and_deposit, emergency_maintenance_procedures 

#### **Layer 5 — Guardrails and Escalation** 

- Configure Bedrock Guardrails with Keystone Living denied topics: legal advice, discrimination claims, competitor comparison. 

- Link the guardrail to the agent. 

- The system prompt must also contain rules for the same denied topics. 

- A denied-topic prompt must be shown blocked on a live test call. 

- Every escalation must auto-create a Connect Case with tenant name, intent, and escalation reason. 

#### **Layer 6 — Observability** 

- Implementation is your choice. 

- Three things must be demonstrable at submission: 

   - per-execution trace for any single call, 

   - at least one system alarm triggered on a test condition, 

   - per-call token cost visible separately from monthly billing. 

#### **Layer 7 — Evaluation** 

- Write at least 15 test scenarios for KEYSAI. Cover routine requests, a request that needs more than one tool call, a policy question answered from the vector database, a denied topic, an emergency escalation, an unverified caller, and a tool failure. 

- Run every scenario and report the pass rate. What counts as a pass is yours to define and document. 

- Document one failure you found: the root cause, the fix, and the pass rate after the fix. 

