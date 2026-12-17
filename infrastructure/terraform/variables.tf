variable "name_prefix" {
  description = "Your name. Every resource is named <name_prefix>-KeystoneLiving-..."
  type        = string

  validation {
    condition     = can(regex("^[a-zA-Z][a-zA-Z0-9]{1,15}$", var.name_prefix))
    error_message = "Use 2-16 letters or digits, starting with a letter (no spaces or hyphens)."
  }
}

variable "aws_region" {
  description = "Region for every resource. Must offer Connect, Lex V2, Connect Cases, Bedrock and AgentCore."
  type        = string
  default     = "eu-central-1"
}

variable "environment" {
  type    = string
  default = "assignment"
}

variable "alert_email" {
  description = "Receives CloudWatch alarm and budget emails. Confirm the SNS subscription email after apply."
  type        = string

  validation {
    condition     = can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", var.alert_email))
    error_message = "alert_email must be an email address."
  }
}

variable "admin_cidr" {
  description = "CIDR allowed to SSH to the vector DB instance (only used when ec2_key_name is set). SSM Session Manager works without it."
  type        = string
  default     = "127.0.0.1/32"
}

variable "ec2_key_name" {
  description = "Optional existing EC2 key pair for SSH to the Qdrant instance. Leave empty to use SSM Session Manager only."
  type        = string
  default     = ""
}

variable "business_timezone" {
  description = "Time zone of the office hours (Mon-Fri 9-18, Sat 10-16). Set to your own time zone to test live calls during your day."
  type        = string
  default     = "America/New_York"
}

# ---------------------------------------------------------------- models
variable "model_id" {
  description = "Bedrock reasoning model or inference profile. Default: Claude Haiku 4.5 via the EU cross-region profile (Claude 3 Haiku is end-of-life on Bedrock)."
  type        = string
  default     = "eu.anthropic.claude-haiku-4-5-20251001-v1:0"
}

variable "model_price_input_per_mtok" {
  description = "USD per million input tokens, used for per-call cost. Check the Bedrock pricing page for your model and region."
  type        = number
  default     = 1.10
}

variable "model_price_output_per_mtok" {
  description = "USD per million output tokens, used for per-call cost."
  type        = number
  default     = 5.50
}

variable "polly_voice_id" {
  description = "Amazon Polly neural voice used by Lex and Connect (text-to-speech)."
  type        = string
  default     = "Joanna"
}

# ---------------------------------------------------------------- images
variable "agent_image_tag" {
  description = "Tag of the KEYSAI agent image in ECR (written to images.auto.tfvars.json by scripts/build_images.py)."
  type        = string
  default     = "latest"
}

variable "embedding_image_tag" {
  description = "Tag of the embedding Lambda image in ECR (written to images.auto.tfvars.json by scripts/build_images.py)."
  type        = string
  default     = "latest"
}

# ---------------------------------------------------------------- vector DB
variable "qdrant_version" {
  description = "Qdrant Docker image tag."
  type        = string
  default     = "v1.19"
}

variable "vector_db_instance_type" {
  description = "The assignment allows t3.micro only."
  type        = string
  default     = "t3.micro"

  validation {
    condition     = var.vector_db_instance_type == "t3.micro"
    error_message = "The assignment requires t3.micro for the vector database."
  }
}

# ---------------------------------------------------------------- Connect
variable "claim_phone_number" {
  description = "Claim a phone number and attach it to the contact flow. Phone numbers have a daily charge."
  type        = bool
  default     = true
}

variable "phone_country_code" {
  type    = string
  default = "US"
}

variable "phone_number_type" {
  description = "DID or TOLL_FREE"
  type        = string
  default     = "DID"
}

variable "associate_cases_with_connect" {
  description = "Associate the Cases domain with the Connect instance so agents see cases in the workspace. Case creation through the API works either way."
  type        = bool
  default     = true
}

# ---------------------------------------------------------------- cost
variable "monthly_budget_usd" {
  type    = number
  default = 30
}
