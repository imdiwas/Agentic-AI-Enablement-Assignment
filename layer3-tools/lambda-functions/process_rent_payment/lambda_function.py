"""
Lambda function: process_rent_payment
Process rent payment for verified tenant
"""

import json
import boto3
import os
import logging
from datetime import datetime
from decimal import Decimal
import uuid

logger = logging.getLogger()
logger.setLevel(logging.INFO)

dynamodb = boto3.resource('dynamodb')
payments_table = dynamodb.Table(os.environ.get('PAYMENTS_TABLE', 'KeystoneLiving-Payments'))
tenants_table = dynamodb.Table(os.environ.get('TENANTS_TABLE', 'KeystoneLiving-Tenants'))


def lambda_handler(event, context):
    """
    Process rent payment
    
    Input:
        unit_number: str
        amount: float
        payment_method: str ('card' or 'bank')
    
    Output:
        transaction_id: str
        status: str
        amount: float
        timestamp: str
    """
    try:
        logger.info(f"Payment request: {json.dumps(event)}")
        
        unit_number = event.get('unit_number')
        amount = float(event.get('amount', 0))
        payment_method = event.get('payment_method', 'card')
        
        if not unit_number or amount <= 0:
            return {
                'statusCode': 400,
                'body': json.dumps({
                    'success': False,
                    'message': 'Invalid parameters'
                })
            }
        
        # Verify tenant exists
        tenant_response = tenants_table.get_item(Key={'unit_number': unit_number})
        if 'Item' not in tenant_response:
            return {
                'statusCode': 404,
                'body': json.dumps({
                    'success': False,
                    'message': 'Tenant not found'
                })
            }
        
        tenant = tenant_response['Item']
        
        # Generate transaction ID
        transaction_id = f"TXN-{uuid.uuid4().hex[:8].upper()}"
        timestamp = datetime.utcnow().isoformat()
        
        # Create payment record
        payment_record = {
            'transaction_id': transaction_id,
            'unit_number': unit_number,
            'tenant_id': tenant.get('tenant_id'),
            'amount': Decimal(str(amount)),
            'payment_method': payment_method,
            'status': 'completed',
            'timestamp': timestamp,
            'created_at': timestamp
        }
        
        # Save to DynamoDB
        payments_table.put_item(Item=payment_record)
        
        logger.info(f"Payment processed: {transaction_id}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'success': True,
                'transaction_id': transaction_id,
                'status': 'completed',
                'amount': amount,
                'payment_method': payment_method,
                'timestamp': timestamp,
                'message': 'Payment processed successfully'
            })
        }
        
    except Exception as e:
        logger.error(f"Error processing payment: {str(e)}", exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps({
                'success': False,
                'message': 'Payment processing failed'
            })
        }
