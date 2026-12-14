"""
MCP Client for communicating with AgentCore Gateway
"""

import httpx
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


class MCPClient:
    """Client for calling Lambda tools via MCP Gateway"""
    
    def __init__(self, gateway_url: str):
        self.gateway_url = gateway_url
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def call_tool(self, tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
        """
        Call a tool via MCP Gateway
        
        Args:
            tool_name: Name of the tool to call
            tool_input: Input parameters for the tool
            
        Returns:
            Tool execution result
        """
        try:
            logger.info(f"Calling tool {tool_name} via MCP Gateway")
            
            payload = {
                "jsonrpc": "2.0",
                "method": "tools/call",
                "params": {
                    "name": tool_name,
                    "arguments": tool_input
                },
                "id": 1
            }
            
            response = await self.client.post(
                f"{self.gateway_url}/mcp",
                json=payload,
                headers={"Content-Type": "application/json"}
            )
            
            response.raise_for_status()
            result = response.json()
            
            if "error" in result:
                logger.error(f"Tool call error: {result['error']}")
                raise Exception(f"Tool call failed: {result['error']}")
            
            logger.info(f"Tool {tool_name} completed successfully")
            return result.get("result", {})
            
        except httpx.HTTPError as e:
            logger.error(f"HTTP error calling tool {tool_name}: {e}")
            raise
        except Exception as e:
            logger.error(f"Error calling tool {tool_name}: {e}")
            raise
    
    async def list_tools(self) -> list:
        """List available tools from MCP Gateway"""
        try:
            payload = {
                "jsonrpc": "2.0",
                "method": "tools/list",
                "id": 1
            }
            
            response = await self.client.post(
                f"{self.gateway_url}/mcp",
                json=payload,
                headers={"Content-Type": "application/json"}
            )
            
            response.raise_for_status()
            result = response.json()
            
            return result.get("result", {}).get("tools", [])
            
        except Exception as e:
            logger.error(f"Error listing tools: {e}")
            return []
    
    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()
