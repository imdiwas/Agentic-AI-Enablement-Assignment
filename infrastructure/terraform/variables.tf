variable "aws_region" {
  description = "AWS region for resources"
  type        = string
  default     = "eu-central-1"
}

variable "environment" {
  description = "Environment name"
  type        = string
  default     = "production"
}

variable "name_prefix" {
  description = "Prefix for resource names (use your name)"
  type        = string
  default     = "yourname" # CHANGE THIS TO YOUR NAME

  validation {
    condition     = length(var.name_prefix) > 0
    error_message = "The name_prefix must not be empty. Use your name."
  }
}

variable "alert_email" {
  description = "Email address for cost and error alerts"
  type        = string
  default     = "your-email@example.com" # CHANGE THIS
}

variable "admin_cidr" {
  description = "CIDR block for SSH admin access to EC2"
  type        = string
  default     = "0.0.0.0/0" # Restrict this to your IP in production
}

variable "ec2_key_name" {
  description = "EC2 key pair name for SSH access"
  type        = string
  default     = "" # Create a key pair first
}

variable "enable_xray" {
  description = "Enable AWS X-Ray tracing"
  type        = bool
  default     = true
}
