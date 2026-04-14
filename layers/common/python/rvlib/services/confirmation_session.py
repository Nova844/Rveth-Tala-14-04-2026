"""
Confirmation Session Management for Bedrock Agent Return Control Flow.

This module handles storing and retrieving pending confirmation state
when Bedrock returns control for user confirmation.
"""
import boto3
import json
import os
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, Any, Optional

# DynamoDB table name from environment
CONFIRMATION_TABLE = os.environ.get('CONFIRMATION_SESSION_TABLE')

dynamodb = boto3.resource('dynamodb')


class DecimalEncoder(json.JSONEncoder):
    """Helper to encode Decimal types for JSON serialization."""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super(DecimalEncoder, self).default(obj)


def store_pending_confirmation(
    session_id: str,
    invocation_id: str,
    invocation_inputs: Dict[str, Any],
    session_attributes: Dict[str, Any],
    ttl_minutes: int = 30
) -> bool:
    """
    Store pending confirmation data in DynamoDB.

    Args:
        session_id: The Bedrock agent session ID (phone number)
        invocation_id: Unique ID for this invocation from Bedrock
        invocation_inputs: The full invocation inputs object from returnControl
        session_attributes: The current Bedrock session attributes to persist. # <--- ADDED
        ttl_minutes: Time-to-live in minutes (default: 30)

    Returns:
        bool: True if stored successfully, False otherwise
    """
    if not CONFIRMATION_TABLE:
        print("ERROR: CONFIRMATION_SESSION_TABLE environment variable not set")
        return False

    try:
        table = dynamodb.Table(CONFIRMATION_TABLE)
        
        # 

        # Calculate TTL (Unix timestamp)
        ttl_timestamp = int((datetime.utcnow() + timedelta(minutes=ttl_minutes)).timestamp())

        # Prepare item
        item = {
            'session_id': session_id,
            'invocation_id': invocation_id,
            'invocation_inputs': json.dumps(invocation_inputs, cls=DecimalEncoder),
            'session_attributes': json.dumps(session_attributes, cls=DecimalEncoder),
            'created_at': datetime.utcnow().isoformat(),
            'ttl': ttl_timestamp
        }

        # Store in DynamoDB
        table.put_item(Item=item)

        print(f"Stored confirmation session: {session_id} -> {invocation_id}")
        return True

    except Exception as e:
        print(f"Error storing confirmation session: {e}")
        import traceback
        traceback.print_exc()
        return False


def get_pending_confirmation(session_id: str) -> Optional[Dict[str, Any]]:
    """
    Retrieve pending confirmation data from DynamoDB.

    Args:
        session_id: The Bedrock agent session ID (phone number)

    Returns:
        Dict with 'invocation_id', 'invocation_inputs', and 'session_attributes', or None. # <--- UPDATED
    """
    if not CONFIRMATION_TABLE:
        print("ERROR: CONFIRMATION_SESSION_TABLE environment variable not set")
        return None

    try:
        table = dynamodb.Table(CONFIRMATION_TABLE)

        response = table.get_item(Key={'session_id': session_id})

        if 'Item' not in response:
            print(f"No pending confirmation found for session: {session_id}")
            return None

        item = response['Item']

        # Parse data from JSON string
        invocation_inputs = json.loads(item['invocation_inputs'])
        # <--- ADDED: Parsing session_attributes
        session_attributes = json.loads(item.get('session_attributes', '{}'))


        return {
            'invocation_id': item['invocation_id'],
            'invocation_inputs': invocation_inputs,
            'session_attributes': session_attributes,
            'created_at': item.get('created_at')
        }

    except Exception as e:
        print(f"Error retrieving confirmation session: {e}")
        import traceback
        traceback.print_exc()
        return None


def clear_pending_confirmation(session_id: str) -> bool:
    """
    Delete pending confirmation data from DynamoDB.

    Args:
        session_id: The Bedrock agent session ID (phone number)

    Returns:
        bool: True if deleted successfully, False otherwise
    """
    if not CONFIRMATION_TABLE:
        print("ERROR: CONFIRMATION_SESSION_TABLE environment variable not set")
        return False

    try:
        table = dynamodb.Table(CONFIRMATION_TABLE)

        table.delete_item(Key={'session_id': session_id})

        print(f"Cleared confirmation session: {session_id}")
        return True

    except Exception as e:
        print(f"Error clearing confirmation session: {e}")
        import traceback
        traceback.print_exc()
        return False


def is_affirmative(user_response: str) -> bool:
    """
    Determine if user response is affirmative (Yes) or negative (No).

    Args:
        user_response: The user's text response

    Returns:
        bool: True if affirmative, False otherwise
    """
    response_lower = user_response.lower().strip()

    # Affirmative responses
    affirmative = [
        'yes', 'yeah', 'yep', 'yup', 'sure', 'ok', 'okay',
        'confirm', 'confirmed', 'proceed', 'go ahead', 'do it',
        'correct', 'right', 'true', 'affirmative', '✓', '✅'
    ]

    # Check if response starts with affirmative word
    for word in affirmative:
        if response_lower.startswith(word) or response_lower == word:
            return True

    return False