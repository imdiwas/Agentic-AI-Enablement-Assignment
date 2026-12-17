# KEYSAI infrastructure (Terraform)

One Terraform root creates the whole stack in one region (default `eu-central-1`).
All names start with `<name_prefix>-KeystoneLiving`. ECR repositories are lowercase,
and the AgentCore Runtime name uses underscores because those resources don't allow
uppercase letters or hyphens.

| File | What it creates |
|---|---|
| `network.tf` | VPC, one public subnet, security groups (Qdrant reachable only from the embedding Lambda). No NAT gateway. |
| `dynamodb.tf` | Tenants, Leases, Payments, Maintenance, CallLogs, Sessions (on-demand) |
| `tools.tf` | 8 tool Lambdas from `layer3-tools/src`, fault-injection SSM parameter |
| `vectordb.tf` | Qdrant on EC2 **t3.micro** (Amazon Linux 2023, Docker) |
| `embedding.tf` | ECR repo + Lambda container image with the self-hosted bge-small model (also the `search_policies` tool) |
| `gateway.tf` | AgentCore Gateway (MCP, AWS_IAM auth) with one Lambda target per tool |
| `guardrail.tf` | Bedrock Guardrail (denied topics from `layer5-guardrails/denied_topics.json`) |
| `agent_runtime.tf` | ECR repo + AgentCore Runtime for the KEYSAI container |
| `lex.tf` | Lex V2 bot (intents from `layer2-lex/intents.json`), version, `live` alias, fulfillment Lambdas |
| `cases.tf` | Connect Cases domain, fields, layout, general + emergency templates |
| `connect.tf` | Connect instance, business hours, 24x7 hours, general + emergency queues, contact flow, phone number |
| `observability.tf` | SNS email alerts, CloudWatch alarms, dashboard, saved Logs Insights queries, $30 budget |

## Before you apply

1. **AWS credentials.** Run `aws sts get-caller-identity`. It must succeed for the account you want to use.
2. **Bedrock model access.** In the Bedrock console (eu-central-1), confirm you can use
   *Claude Haiku 4.5*. Anthropic models ask for a one-time use-case form. The default model ID is the
   EU cross-region profile `eu.anthropic.claude-haiku-4-5-20251001-v1:0`.
3. **SSH key (optional).** `terraform.tfvars` names the key pair `keystoneliving-vectordb`.
   It must exist in the same region (`bash infrastructure/import-ssh-key.sh`). Otherwise set
   `ec2_key_name = ""` and use SSM Session Manager.
4. **Docker Desktop running.** Needed to build the two images.
5. **Python tools:** `python -m venv .venv`, then `.venv\Scripts\pip install -r requirements-dev.txt` (Windows).
6. Review `terraform.tfvars`. The office hours use `business_timezone`. For live test calls during
   your own day, set your local time zone, for example `Asia/Kathmandu`.

## Apply (three phases)

AgentCore Runtime and the embedding Lambda need their images in ECR before they can be
created, so create the repositories first:

```bash
cd infrastructure/terraform
terraform init

# 1. ECR repositories only
terraform apply -target=aws_ecr_repository.agent -target=aws_ecr_repository.embedding

# 2. Build and push both images (writes images.auto.tfvars.json with the tags)
cd ../..
python scripts/build_images.py

# 3. Everything else (Connect, Lex and Cases take a few minutes)
cd infrastructure/terraform
terraform plan -out=tfplan
terraform apply tfplan

# 4. Seed data, start Qdrant, index the documents, Lex policy for Connect, tracing, smoke test
cd ../..
python scripts/post_deploy.py
```

Then confirm the SNS subscription email so the alarms reach you.

When you change agent or embedding code, run `python scripts/build_images.py` and `terraform apply` again.
Unchanged images are not rebuilt.

## If a step fails

| Error | Fix |
|---|---|
| Image not found while creating the runtime or embedding Lambda | Run phase 2 (`build_images.py`) before phase 3. |
| `AccessDeniedException` calling the model | Model access for Claude Haiku 4.5 is not enabled in this account and region. |
| `Phone number not available: +1...` | Another account claimed the number between search and claim. Run `terraform apply` again; it searches for a new number. |
| Phone number claim fails repeatedly | Set `claim_phone_number = false`, apply, then claim a number in the Connect console and attach it to the `...-main-inbound` flow. |
| Cases domain association fails | Set `associate_cases_with_connect = false`. Cases are still created through the API. |
| `InvalidContactFlowException` | The message lists the failing block. The flow source is `layer1-connect/contact_flow.json.tftpl`. |
| Connect instance alias already taken | Aliases are global. Change `name_prefix`. |
| `terraform destroy` waits a long time on the subnet | The embedding Lambda's network interfaces can take up to 20 minutes to be released. |

## Cost controls

- Stop Qdrant after each test session: `python scripts/env.py stop` (start: `python scripts/env.py start`).
- No NAT gateway, no load balancer, no Fargate. Everything except EC2 and the phone number is billed per request.
- The budget alarms email you at 50%, 80% and 100% of $30, plus a forecast alert.
- Remove everything at the end: `terraform destroy` (this also releases the phone number).
