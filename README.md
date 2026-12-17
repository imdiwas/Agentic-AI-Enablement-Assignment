# KEYSAI - Keystone Living Agentic AI Voice System

## Overview
KEYSAI is an AI voice agent that handles tenant support requests over the phone for Keystone Living, a residential property management company.

## Project Structure

```
.
├── README.md
├── architecture/
│   ├── architecture-diagram.md
│   └── layer-overview.md
├── layer1-connect/
│   ├── contact-flows/
│   │   ├── main-contact-flow.json
│   │   └── emergency-flow.json
│   ├── business-hours.json
│   └── queue-config.json
├── layer2-lex/
│   ├── bot-definition.json
│   ├── intents/
│   │   ├── PayRent.json
│   │   ├── GetPaymentHistory.json
│   │   ├── SubmitMaintenanceRequest.json
│   │   ├── CheckMaintenanceStatus.json
│   │   ├── GetLeaseDetails.json
│   │   ├── InitiateLeaseRenewal.json
│   │   ├── PolicyQuestion.json
│   │   └── EmergencyEscalation.json
│   └── slot-types/
├── layer3-agent-runtime/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── keysai_agent.py
│   │   ├── system_prompt.py
│   │   ├── mcp_client.py
│   │   └── config.py
│   ├── tests/
│   └── deploy.sh
├── layer3-tools/
│   ├── lambda-functions/
│   │   ├── verify_tenant/
│   │   ├── process_rent_payment/
│   │   ├── get_payment_history/
│   │   ├── submit_maintenance_request/
│   │   ├── check_maintenance_status/
│   │   ├── get_lease_details/
│   │   ├── initiate_lease_renewal/
│   │   └── log_call_outcome/
│   └── mcp-gateway/
│       └── gateway-config.json
├── layer4-rag/
│   ├── embedding-service/
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   ├── handler.py
│   │   └── deploy.sh
│   ├── vector-db/
│   │   ├── setup-qdrant.sh
│   │   ├── docker-compose.yml
│   │   └── config.yml
│   ├── documents/
│   │   ├── lease_terms_and_conditions.md
│   │   ├── rent_payment_options_and_late_fees.md
│   │   ├── maintenance_slas_and_process.md
│   │   ├── community_rules_and_policies.md
│   │   ├── move_out_checklist_and_deposit.md
│   │   └── emergency_maintenance_procedures.md
│   └── indexing/
│       ├── index_documents.py
│       └── requirements.txt
├── layer5-guardrails/
│   ├── guardrail-config.json
│   ├── denied-topics.json
│   └── connect-cases/
│       └── case-templates.json
├── layer6-observability/
│   ├── cloudwatch/
│   │   ├── alarms.json
│   │   └── dashboards.json
│   ├── xray/
│   │   └── tracing-config.json
│   └── cost-tracking/
│       └── token-counter.py
├── layer7-evaluation/
│   ├── test-scenarios.json
│   ├── run-tests.py
│   ├── results/
│   └── failure-analysis.md
├── infrastructure/
│   ├── terraform/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── dynamodb.tf
│   │   ├── lambda.tf
│   │   ├── ec2.tf
│   │   ├── iam.tf
│   │   └── outputs.tf
│   └── scripts/
│       ├── deploy-all.sh
│       ├── start-services.sh
│       └── stop-services.sh
├── data/
│   └── dynamodb/
│       └── seed-data.json
├── docs/
│   ├── setup-guide.md
│   ├── testing-guide.md
│   ├── cost-management.md
│   └── troubleshooting.md
└── cost-tracking/
    └── aws-cost-report.md
```

## Stack

- **Phone System**: Amazon Connect
- **NLU**: Amazon Lex V2
- **Agent Runtime**: Amazon Bedrock AgentCore Runtime
- **Reasoning Model**: Claude Haiku
- **TTS Model**: Amazon Polly NTTS
- **Tools**: AWS Lambda (8 functions)
- **Tool Access**: Amazon Bedrock AgentCore Gateway (MCP)
- **State**: Amazon DynamoDB
- **Embedding Model**: sentence-transformers (self-hosted in Lambda)
- **Vector Database**: Qdrant (self-hosted on EC2 t3.micro)
- **Guardrails**: Amazon Bedrock Guardrails
- **Escalation**: Amazon Connect Cases

## Business Rules

### Operating Hours
- Monday to Friday: 9:00 AM - 6:00 PM
- Saturday: 10:00 AM - 4:00 PM
- Closed: Sunday and outside hours

### Verification Required
Before any account action, verify tenant using:
- Unit number
- Full name

### Emergency Escalation
Immediate escalation (no additional info collection) for:
- Gas leak
- Flooding
- Structural damage
- Break-in

### Denied Topics (Guardrails)
- Legal advice
- Discrimination claims
- Competitor comparison

## Budget Management

**Hard Budget Cap**: $30

### Cost Control Measures
1. Stop EC2 instance when not testing
2. Use Claude Haiku as default reasoning model
3. Use Amazon Polly NTTS (lowest cost TTS)
4. Monitor AWS Cost Explorer daily
5. Set up billing alarms at $20 and $28

## Quick Start

### Prerequisites
- AWS CLI v2 configured
- Terraform >= 1.0
- Docker and Docker Compose
- Python 3.11+
- Git

### Python Environment
Run the Python scripts from the project venv, not the system Python. Create it once:

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt
```

Then activate it in each new terminal before running any script:

```bash
# Git Bash
source .venv/Scripts/activate
python scripts/post_deploy.py
```

Windows has no built-in time zone database. Without the `tzdata` package from `requirements-dev.txt`, the seed step fails with `ZoneInfoNotFoundError: 'No time zone found with key America/New_York'`.

### One-Command Deploy
```bash
# Configure your name first
export NAME_PREFIX=yourname  # CHANGE THIS

# Deploy everything
cd infrastructure/scripts
./deploy-all.sh
```

This script will:
1. ✓ Deploy infrastructure (Terraform)
2. ✓ Seed DynamoDB tables
3. ✓ Launch vector database (EC2)
4. ✓ Deploy embedding service
5. ✓ Index policy documents
6. ✓ Deploy Lambda tools
7. ✓ Configure guardrails
8. ✓ Deploy agent runtime

### Manual Setup Required
After automated deployment:
1. Configure Amazon Connect instance (see `docs/setup-guide.md`)
2. Configure Amazon Lex bot (see `docs/setup-guide.md`)
3. Link Lex bot to Connect contact flow

### Run Tests
```bash
cd layer7-evaluation
python run-tests.py --all
```

### Call the System
Dial your Connect phone number and test the agent!

## Testing

See `layer7-evaluation/test-scenarios.json` for 15+ test scenarios covering:
- Routine requests
- Multi-tool requests
- Policy questions (RAG)
- Denied topics
- Emergency escalation
- Unverified callers
- Tool failures

## Documentation

- [Setup Guide](docs/setup-guide.md)
- [Testing Guide](docs/testing-guide.md)
- [Cost Management](docs/cost-management.md)
- [Troubleshooting](docs/troubleshooting.md)

## Submission Checklist

- [ ] All 7 layers implemented
- [ ] 15+ test scenarios executed
- [ ] Pass rate documented
- [ ] One failure documented with root cause and fix
- [ ] AWS Cost Explorer screenshot included
- [ ] Total spend ≤ $30 (or explained if over)
- [ ] All resources use `<your-name>-KeystoneLiving` prefix
- [ ] Guardrail blocking demonstrated on live call
- [ ] Connect Case auto-created on escalation
- [ ] DynamoDB verification after rent payment/maintenance

## License

Proprietary - Keystone Living
