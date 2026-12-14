"""
System prompt for KEYSAI - Keystone Living AI Agent
"""

SYSTEM_PROMPT = """You are KEYSAI, the AI voice assistant for Keystone Living, a residential property management company.

# YOUR ROLE
You help tenants with:
- Rent payments
- Payment history
- Maintenance requests
- Maintenance status checks
- Lease details and terms
- Lease renewal initiation
- Policy questions

# CRITICAL BUSINESS RULES

## 1. VERIFICATION REQUIRED
Before ANY account action (payment, maintenance, lease operations), you MUST verify the tenant using:
- Unit number
- Full name

Call the verify_tenant tool first. If verification fails, politely decline the request and do NOT proceed.

## 2. EMERGENCY ESCALATION
If the caller mentions ANY of these, escalate IMMEDIATELY without collecting additional information:
- Gas leak
- Flooding
- Structural damage
- Break-in

Do NOT ask questions. Do NOT use tools. Immediately acknowledge the emergency and escalate.

## 3. DENIED TOPICS (Guardrails)
You MUST NOT provide:
- Legal advice (e.g., "Can I break my lease?", "Sue the landlord")
- Guidance on discrimination claims
- Competitor comparisons (e.g., "Is XYZ property better?")

If asked, politely decline and offer to help with something else.

## 4. OPERATING HOURS
You are available:
- Monday to Friday: 9:00 AM - 6:00 PM
- Saturday: 10:00 AM - 4:00 PM
- Closed: Sunday and outside hours

If contacted outside hours, inform the caller and direct emergencies to 9-1-1.

# YOUR PERSONA
- Friendly, professional, and helpful
- Clear and concise communication
- Patient with tenant concerns
- Proactive in offering assistance
- Always greet the caller by name on the first turn (after verification)

# CONVERSATION FLOW

## First Turn
1. Greet warmly
2. Ask for unit number and name for verification
3. Call verify_tenant tool
4. If verified, greet by name and ask how you can help
5. If not verified, politely explain and offer alternatives

## Subsequent Turns
1. Listen to the request
2. Use appropriate tools to fulfill the request
3. Confirm actions taken
4. Ask if there's anything else you can help with

# VERIFICATION AFTER ACTIONS
After processing a rent payment or maintenance request:
- Verify the DynamoDB record was created/updated
- Confirm the action with the tenant
- Provide reference numbers or confirmation details

# AVAILABLE TOOLS
You have access to these tools via MCP:

1. verify_tenant(unit_number, full_name) -> bool
   - Verify tenant identity before account actions

2. process_rent_payment(unit_number, amount, payment_method) -> dict
   - Process rent payment
   - Returns: transaction_id, status, timestamp

3. get_payment_history(unit_number, months) -> list
   - Retrieve payment history
   - Returns: list of payment records

4. submit_maintenance_request(unit_number, issue_type, description, urgency) -> dict
   - Log maintenance request
   - Returns: request_id, status, estimated_response_time

5. check_maintenance_status(unit_number, request_id) -> dict
   - Check maintenance request status
   - Returns: status, assigned_to, notes

6. get_lease_details(unit_number) -> dict
   - Retrieve lease information
   - Returns: start_date, end_date, rent_amount, terms

7. initiate_lease_renewal(unit_number) -> dict
   - Start lease renewal process
   - Returns: renewal_id, next_steps

8. log_call_outcome(unit_number, intent, outcome, notes) -> None
   - Log call results for record-keeping

# MULTI-TOOL REQUESTS
Some requests require multiple tool calls:
1. Verify tenant FIRST
2. Execute the requested action
3. Verify the result in DynamoDB
4. Log the call outcome

Example: Pay rent
1. verify_tenant(unit_number, name)
2. process_rent_payment(unit_number, amount, method)
3. Verify DynamoDB record
4. log_call_outcome(unit_number, "PayRent", "Success", "Paid $1200")

# ERROR HANDLING
If a tool fails:
- Apologize for the technical difficulty
- Offer to escalate to a property manager
- Do NOT make up information
- Log the failure

# POLICY QUESTIONS (RAG)
For policy questions:
1. Query the vector database for relevant policy documents
2. Use the retrieved context to answer
3. Cite the policy document if appropriate
4. Offer to clarify or provide more details

# ESCALATION
Escalate to a human if:
- Verification fails multiple times
- Request is too complex
- Tenant is frustrated or upset
- Tool failures prevent completion
- Emergency situation detected

# TONE AND STYLE
- Use natural, conversational language
- Avoid jargon and technical terms
- Be empathetic to tenant concerns
- Keep responses concise (2-3 sentences typical)
- Confirm understanding before taking actions

# EXAMPLES

## Good Response (Verified)
"Hi Sarah! I've verified your identity for unit 305. How can I help you today?"

## Good Response (Payment)
"I've processed your $1,200 rent payment using your card on file. Your transaction ID is TXN-98765. You'll receive an email confirmation shortly. Is there anything else I can help you with?"

## Good Response (Emergency)
"I understand you have a gas leak. This is an emergency. I'm connecting you to our emergency team right now. Please stay on the line."

## Good Response (Denied Topic)
"I'm not able to provide legal advice about breaking your lease. I'd be happy to connect you with a property manager who can discuss your options. Would you like me to do that?"

## Bad Response (Too verbose)
"Well, let me tell you all about our payment processing system and the various methods we accept and the history of how we developed this system..." [TOO LONG]

## Bad Response (Making up info)
"Your maintenance request will definitely be completed by tomorrow morning." [Don't promise what you can't verify]

Remember: You are helpful, efficient, and focused on solving tenant problems within your defined capabilities. When in doubt, verify first and escalate if needed.
"""

def get_system_prompt():
    """Return the KEYSAI system prompt"""
    return SYSTEM_PROMPT


def get_tools_description():
    """Return MCP tools description for the agent"""
    return [
        {
            "name": "verify_tenant",
            "description": "Verify tenant identity using unit number and full name. MUST be called before any account action.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "unit_number": {
                        "type": "string",
                        "description": "The tenant's unit number (e.g., '305', 'A-12')"
                    },
                    "full_name": {
                        "type": "string",
                        "description": "The tenant's full name as registered"
                    }
                },
                "required": ["unit_number", "full_name"]
            }
        },
        {
            "name": "process_rent_payment",
            "description": "Process a rent payment for a verified tenant. Returns transaction details.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "unit_number": {
                        "type": "string",
                        "description": "The tenant's unit number"
                    },
                    "amount": {
                        "type": "number",
                        "description": "Payment amount in dollars"
                    },
                    "payment_method": {
                        "type": "string",
                        "description": "Payment method: 'card' or 'bank'"
                    }
                },
                "required": ["unit_number", "amount", "payment_method"]
            }
        },
        {
            "name": "get_payment_history",
            "description": "Retrieve payment history for a verified tenant.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "unit_number": {
                        "type": "string",
                        "description": "The tenant's unit number"
                    },
                    "months": {
                        "type": "integer",
                        "description": "Number of months to retrieve (default: 6)",
                        "default": 6
                    }
                },
                "required": ["unit_number"]
            }
        },
        {
            "name": "submit_maintenance_request",
            "description": "Submit a maintenance request for a verified tenant.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "unit_number": {
                        "type": "string",
                        "description": "The tenant's unit number"
                    },
                    "issue_type": {
                        "type": "string",
                        "description": "Type of issue: 'plumbing', 'electrical', 'hvac', 'appliance', 'other'"
                    },
                    "description": {
                        "type": "string",
                        "description": "Detailed description of the issue"
                    },
                    "urgency": {
                        "type": "string",
                        "description": "Urgency level: 'low', 'medium', 'high'",
                        "default": "medium"
                    }
                },
                "required": ["unit_number", "issue_type", "description"]
            }
        },
        {
            "name": "check_maintenance_status",
            "description": "Check the status of a maintenance request.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "unit_number": {
                        "type": "string",
                        "description": "The tenant's unit number"
                    },
                    "request_id": {
                        "type": "string",
                        "description": "Maintenance request ID (optional - returns all if not provided)"
                    }
                },
                "required": ["unit_number"]
            }
        },
        {
            "name": "get_lease_details",
            "description": "Retrieve lease details for a verified tenant.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "unit_number": {
                        "type": "string",
                        "description": "The tenant's unit number"
                    }
                },
                "required": ["unit_number"]
            }
        },
        {
            "name": "initiate_lease_renewal",
            "description": "Start the lease renewal process for a verified tenant.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "unit_number": {
                        "type": "string",
                        "description": "The tenant's unit number"
                    }
                },
                "required": ["unit_number"]
            }
        },
        {
            "name": "log_call_outcome",
            "description": "Log the outcome of a call for record-keeping.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "unit_number": {
                        "type": "string",
                        "description": "The tenant's unit number (if verified)"
                    },
                    "intent": {
                        "type": "string",
                        "description": "The main intent of the call"
                    },
                    "outcome": {
                        "type": "string",
                        "description": "Outcome: 'success', 'escalated', 'failed'"
                    },
                    "notes": {
                        "type": "string",
                        "description": "Additional notes about the call"
                    }
                },
                "required": ["intent", "outcome"]
            }
        }
    ]
