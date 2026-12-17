# KEYSAI deployment settings. Edit before `terraform apply`.

# Your name: every resource is named diwas-KeystoneLiving-...
name_prefix = "diwas"

aws_region  = "eu-central-1"
environment = "assignment"

# CloudWatch alarm and budget emails. Confirm the SNS subscription email after apply.
alert_email = "diwasneupane@lftechnology.com"

# Optional SSH to the Qdrant instance (SSM Session Manager works without a key).
# admin_cidr should be your own public IP with /32.
ec2_key_name = "keystoneliving-vectordb"
admin_cidr   = "104.28.0.0/24"

# Office hours (Mon-Fri 9-18, Sat 10-16) are evaluated in this time zone.
# For live test calls during your own daytime you can set e.g. "Asia/Kathmandu".
business_timezone = "Asia/Kathmandu"

# Reasoning model (Bedrock). Claude Haiku 4.5 via the EU cross-region inference profile.
model_id                    = "eu.anthropic.claude-haiku-4-5-20251001-v1:0"
model_price_input_per_mtok  = 1.10
model_price_output_per_mtok = 5.50

# Connect phone number (has a small daily charge while claimed).
claim_phone_number = true
phone_country_code = "US"
phone_number_type  = "DID"

monthly_budget_usd = 30

# agent_image_tag and embedding_image_tag are written to images.auto.tfvars.json
# by scripts/build_images.py. Do not set them here.
