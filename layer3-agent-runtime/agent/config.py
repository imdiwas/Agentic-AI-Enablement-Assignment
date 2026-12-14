"""
Configuration for KEYSAI Agent
"""

import os
from typing import Optional


class Config:
    """Configuration class for KEYSAI"""
    
    def __init__(self):
        # AWS Configuration
        self.aws_region = os.getenv("AWS_DEFAULT_REGION", "eu-central-1")
        self.aws_account_id = os.getenv("AWS_ACCOUNT_ID", "")
        
        # Bedrock Configuration
        self.bedrock_model_id = "anthropic.claude-3-haiku-20240307-v1:0"
        self.bedrock_guardrail_id = os.getenv("BEDROCK_GUARDRAIL_ID", "")
        self.bedrock_guardrail_version = os.getenv("BEDROCK_GUARDRAIL_VERSION", "DRAFT")
        
        # MCP Gateway Configuration
        self.mcp_gateway_url = os.getenv(
            "MCP_GATEWAY_URL",
            "https://bedrock-agent-runtime.eu-central-1.amazonaws.com"
        )
        
        # DynamoDB Tables
        self.table_prefix = os.getenv("TABLE_PREFIX", "KeystoneLiving")
        self.tenants_table = f"{self.table_prefix}-Tenants"
        self.payments_table = f"{self.table_prefix}-Payments"
        self.maintenance_table = f"{self.table_prefix}-Maintenance"
        self.leases_table = f"{self.table_prefix}-Leases"
        self.call_logs_table = f"{self.table_prefix}-CallLogs"
        
        # Vector DB Configuration
        self.qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333")
        self.qdrant_collection = "keystone_policies"
        
        # Embedding Service
        self.embedding_service_url = os.getenv("EMBEDDING_SERVICE_URL", "")
        
        # Agent Configuration
        self.max_tokens = int(os.getenv("MAX_TOKENS", "1024"))
        self.temperature = float(os.getenv("TEMPERATURE", "0.7"))
        self.session_timeout_seconds = int(os.getenv("SESSION_TIMEOUT", "900"))  # 15 minutes
        
        # Business Rules
        self.business_hours = {
            "monday": {"start": "09:00", "end": "18:00"},
            "tuesday": {"start": "09:00", "end": "18:00"},
            "wednesday": {"start": "09:00", "end": "18:00"},
            "thursday": {"start": "09:00", "end": "18:00"},
            "friday": {"start": "09:00", "end": "18:00"},
            "saturday": {"start": "10:00", "end": "16:00"},
            "sunday": None  # Closed
        }
        
        # Emergency Keywords
        self.emergency_keywords = [
            "gas leak", "flooding", "flood", "structural damage",
            "break in", "break-in", "broke in", "emergency"
        ]
        
        # Logging
        self.log_level = os.getenv("LOG_LEVEL", "INFO")
        self.cloudwatch_log_group = f"/aws/bedrock/agentcore/{self.table_prefix}"
        
    def validate(self) -> bool:
        """Validate required configuration"""
        required = [
            self.aws_region,
            self.mcp_gateway_url
        ]
        return all(required)
    
    def to_dict(self) -> dict:
        """Convert config to dictionary"""
        return {
            "aws_region": self.aws_region,
            "bedrock_model_id": self.bedrock_model_id,
            "mcp_gateway_url": self.mcp_gateway_url,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature
        }
