"""
Lambda function: verify_tenant
Verifies tenant identity using unit number and full name
"""

import json
import boto3
import os
import logging
from decimal import Decimal

logger = logging.getLogger()
logger.setLevel(logging.INFO)

dynamodb = boto3.resource('dynamodb')
table_name = os.environ.get('TENANTS_TABLE', 'KeystoneLiving-Tenants')
table = dynamodb.Table(table_name)


def lambda_handler(event, context):
    """
    Verify tenant identity
    
    Input:
        unit_number: str - Tenant's unit number
        full_name: str - Tenant's full name
    
    Output:
        verified: bool
        tenant_id: str (if verified)
        message: str
    """
    try:
        logger.info(f"Verification request: {json.dumps(event)}")
        
        # Extract parameters
        unit_number = event.get('unit_number', '').strip()
        full_name = event.get('full_name', '').strip().lower()
        
        if not unit_number or not full_name:
            return {
                'statusCode': 400,
                'body': json.dumps({
                    'verified': False,
                    'message': 'Unit number and full name are required'
                })
            }
        
        # Query DynamoDB for tenant
        response = table.get_item(
            Key={'unit_number': unit_number}
        )
        
        if 'Item' not in response:
            logger.warning(f"Unit {unit_number} not found")
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'verified': False,
                    'message': 'Unit number not found'
                })
            }
        
        tenant = response['Item']
        stored_name = tenant.get('full_name', '').lower()
        
        # Verify name match
        if stored_name == full_name:
            logger.info(f"Tenant verified: {unit_number}")
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'verified': True,
                    'tenant_id': tenant.get('tenant_id'),
                    'unit_number': unit_number,
                    'full_name': tenant.get('full_name'),
                    'message': 'Tenant verified successfully'
                })
            }
        else:
            logger.warning(f"Name mismatch for unit {unit_number}")
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'verified': False,
                    'message': 'Name does not match our records'
                })
            }
            
    except Exception as e:
        logger.error(f"Error verifying tenant: {str(e)}", exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps({
                'verified': False,
                'message': 'An error occurred during verification'
            })
        }
