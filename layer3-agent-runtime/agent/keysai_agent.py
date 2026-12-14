"""
KEYSAI Agent - Main agent runtime for Keystone Living
Runs in AgentCore Runtime container with Claude Haiku
"""

import os
import json
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

import boto3
from anthropic import Anthropic
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
import uvicorn

from .system_prompt import get_system_prompt, get_tools_description
from .mcp_client import MCPClient
from .config import Config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(title="KEYSAI Agent", version="1.0.0")

# Initialize clients
config = Config()
anthropic_client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
bedrock_client = boto3.client('bedrock-runtime', region_name=config.aws_region)
mcp_client = MCPClient(config.mcp_gateway_url)

# Token tracking
token_usage = {
    "total_input_tokens": 0,
    "total_output_tokens": 0,
    "total_cost": 0.0,
    "calls": 0
}


class AgentRequest(BaseModel):
    """Request model for agent invocation"""
    session_id: str
    input_text: str
    session_attributes: Optional[Dict[str, Any]] = {}
    

class AgentResponse(BaseModel):
    """Response model for agent"""
    session_id: str
    output_text: str
    session_attributes: Dict[str, Any]
    action: str  # 'continue', 'complete', 'escalate', 'escalate_emergency'
    

class KEYSAIAgent:
    """Main KEYSAI agent class"""
    
    def __init__(self):
        self.system_prompt = get_system_prompt()
        self.tools = get_tools_description()
        self.sessions = {}  # In-memory session storage
        
    def get_session(self, session_id: str) -> Dict[str, Any]:
        """Get or create session"""
        if session_id not in self.sessions:
            self.sessions[session_id] = {
                "conversation_history": [],
                "verified": False,
                "tenant_name": None,
                "unit_number": None,
                "created_at": datetime.utcnow().isoformat()
            }
        return self.sessions[session_id]
    
    def detect_emergency(self, text: str) -> bool:
        """Detect emergency keywords"""
        emergency_keywords = [
            "gas leak", "flooding", "flood", "water everywhere",
            "structural damage", "break in", "break-in", "broke in",
            "ceiling falling", "emergency", "gas smell"
        ]
        text_lower = text.lower()
        return any(keyword in text_lower for keyword in emergency_keywords)
    
    def calculate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """Calculate cost for Claude Haiku"""
        # Claude Haiku pricing (as of 2024)
        input_cost_per_1k = 0.00025  # $0.25 per 1M tokens
        output_cost_per_1k = 0.00125  # $1.25 per 1M tokens
        
        input_cost = (input_tokens / 1000) * input_cost_per_1k
        output_cost = (output_tokens / 1000) * output_cost_per_1k
        
        return input_cost + output_cost
    
    async def process_request(
        self, 
        session_id: str, 
        input_text: str,
        session_attributes: Dict[str, Any]
    ) -> AgentResponse:
        """Process incoming request"""
        
        # Get session
        session = self.get_session(session_id)
        
        # Check for emergency
        if self.detect_emergency(input_text):
            logger.warning(f"Emergency detected in session {session_id}: {input_text}")
            return AgentResponse(
                session_id=session_id,
                output_text="I understand this is an emergency. I'm connecting you to our emergency team immediately.",
                session_attributes=session_attributes,
                action="escalate_emergency"
            )
        
        # Build conversation history
        messages = session["conversation_history"].copy()
        messages.append({
            "role": "user",
            "content": input_text
        })
        
        # Call Claude Haiku with tools
        try:
            response = await self._call_claude(messages)
            
            # Track tokens and cost
            input_tokens = response.usage.input_tokens
            output_tokens = response.usage.output_tokens
            cost = self.calculate_cost(input_tokens, output_tokens)
            
            token_usage["total_input_tokens"] += input_tokens
            token_usage["total_output_tokens"] += output_tokens
            token_usage["total_cost"] += cost
            token_usage["calls"] += 1
            
            logger.info(f"Session {session_id} - Tokens: {input_tokens} in, {output_tokens} out, Cost: ${cost:.6f}")
            
            # Process response
            assistant_response = await self._process_claude_response(response, session)
            
            # Update conversation history
            session["conversation_history"].append({"role": "user", "content": input_text})
            session["conversation_history"].append({"role": "assistant", "content": assistant_response})
            
            # Determine action
            action = "continue"
            if "connect you" in assistant_response.lower() or "transfer" in assistant_response.lower():
                action = "escalate"
            elif "anything else" in assistant_response.lower():
                action = "complete"
            
            return AgentResponse(
                session_id=session_id,
                output_text=assistant_response,
                session_attributes=session_attributes,
                action=action
            )
            
        except Exception as e:
            logger.error(f"Error processing request: {e}", exc_info=True)
            return AgentResponse(
                session_id=session_id,
                output_text="I apologize, but I'm experiencing technical difficulties. Let me connect you with a property manager.",
                session_attributes=session_attributes,
                action="escalate"
            )
    
    async def _call_claude(self, messages: List[Dict]) -> Any:
        """Call Claude Haiku via Bedrock"""
        
        # Use Bedrock for Claude Haiku
        model_id = "anthropic.claude-3-haiku-20240307-v1:0"
        
        body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 1024,
            "system": self.system_prompt,
            "messages": messages,
            "tools": self.tools,
            "temperature": 0.7
        }
        
        response = bedrock_client.invoke_model(
            modelId=model_id,
            body=json.dumps(body)
        )
        
        response_body = json.loads(response['body'].read())
        
        # Convert to anthropic-compatible format
        class Usage:
            def __init__(self, input_tokens, output_tokens):
                self.input_tokens = input_tokens
                self.output_tokens = output_tokens
        
        class Response:
            def __init__(self, content, usage, stop_reason):
                self.content = content
                self.usage = usage
                self.stop_reason = stop_reason
        
        return Response(
            content=response_body.get("content", []),
            usage=Usage(
                response_body["usage"]["input_tokens"],
                response_body["usage"]["output_tokens"]
            ),
            stop_reason=response_body.get("stop_reason")
        )
    
    async def _process_claude_response(self, response: Any, session: Dict) -> str:
        """Process Claude response and handle tool calls"""
        
        content_blocks = response.content
        final_text = ""
        
        for block in content_blocks:
            if isinstance(block, dict):
                if block.get("type") == "text":
                    final_text += block.get("text", "")
                elif block.get("type") == "tool_use":
                    # Handle tool call
                    tool_name = block.get("name")
                    tool_input = block.get("input", {})
                    
                    logger.info(f"Tool call: {tool_name} with input {tool_input}")
                    
                    # Call tool via MCP
                    try:
                        tool_result = await mcp_client.call_tool(tool_name, tool_input)
                        
                        # Handle verification
                        if tool_name == "verify_tenant" and tool_result.get("verified"):
                            session["verified"] = True
                            session["tenant_name"] = tool_input.get("full_name")
                            session["unit_number"] = tool_input.get("unit_number")
                        
                        # Include result in response context
                        logger.info(f"Tool result: {tool_result}")
                        
                    except Exception as e:
                        logger.error(f"Tool call failed: {e}")
                        final_text += f"I encountered an error while processing that request. "
            else:
                # Handle anthropic ContentBlock objects
                if hasattr(block, 'text'):
                    final_text += block.text
                elif hasattr(block, 'type') and block.type == 'tool_use':
                    # Similar tool handling
                    pass
        
        # Greeting on first turn if verified
        if session["verified"] and not session["conversation_history"]:
            tenant_name = session["tenant_name"].split()[0]  # First name
            final_text = f"Hi {tenant_name}! " + final_text
        
        return final_text.strip() or "I'm here to help. What can I do for you today?"


# Initialize agent
agent = KEYSAIAgent()


@app.post("/invoke", response_model=AgentResponse)
async def invoke_agent(request: AgentRequest):
    """Main endpoint for agent invocation"""
    logger.info(f"Received request for session {request.session_id}")
    
    try:
        response = await agent.process_request(
            request.session_id,
            request.input_text,
            request.session_attributes
        )
        return response
    except Exception as e:
        logger.error(f"Error in invoke_agent: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0"
    }


@app.get("/metrics")
async def get_metrics():
    """Get token usage and cost metrics"""
    avg_cost_per_call = (
        token_usage["total_cost"] / token_usage["calls"] 
        if token_usage["calls"] > 0 else 0
    )
    
    return {
        "total_input_tokens": token_usage["total_input_tokens"],
        "total_output_tokens": token_usage["total_output_tokens"],
        "total_tokens": token_usage["total_input_tokens"] + token_usage["total_output_tokens"],
        "total_cost_usd": round(token_usage["total_cost"], 6),
        "total_calls": token_usage["calls"],
        "avg_cost_per_call": round(avg_cost_per_call, 6)
    }


@app.post("/reset_session")
async def reset_session(session_id: str):
    """Reset a session"""
    if session_id in agent.sessions:
        del agent.sessions[session_id]
        return {"status": "reset", "session_id": session_id}
    return {"status": "not_found", "session_id": session_id}


if __name__ == "__main__":
    port = int(os.getenv("PORT", 8080))
    uvicorn.run(app, host="0.0.0.0", port=port)
