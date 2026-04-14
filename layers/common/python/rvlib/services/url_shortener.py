"""
URL Shortener Helper Module
Provides functions to create and manage short URLs
"""
import os
import random
import string
import boto3
from datetime import datetime, timedelta
from typing import Dict, Optional

# Initialize DynamoDB client
dynamodb = boto3.resource('dynamodb')

def increment_access_count(short_code: str, table_name: str) -> bool:
    """
    Atomically increments the access count for a short URL and updates the last_accessed timestamp.

    Args:
        short_code: The short code to update.
        table_name: DynamoDB table name.

    Returns:
        bool: True if the update was successful, False otherwise.
    """
    table = dynamodb.Table(table_name)
    try:
        table.update_item(
            Key={'short_code': short_code},
            UpdateExpression="SET accessed_count = accessed_count + :val, last_accessed = :ts",
            ExpressionAttributeValues={
                ':val': 1,
                ':ts': datetime.utcnow().isoformat()
            },
            ConditionExpression='attribute_exists(short_code)' # Ensure we only update existing items
        )
        return True
    except dynamodb.meta.client.exceptions.ConditionalCheckFailedException:
        print(f"Attempted to update non-existent short_code: {short_code}")
        return False
    except Exception as e:
        print(f"Error updating access count for short_code '{short_code}': {e}")
        return False

def generate_short_code(length: int = 8) -> str:
    """
    Generate a random short code.

    Args:
        length: Length of the short code (default: 8)

    Returns:
        str: Random alphanumeric string (A-Za-z0-9)

    Example: "aB3xY9mK"
    """
    chars = string.ascii_letters + string.digits  # A-Za-z0-9 (62 characters)
    return ''.join(random.choices(chars, k=length))


def create_short_url(
    document_type: str,
    document_number: str,
    s3_bucket: str,
    s3_key: str,
    business_id: str,
    api_base_url: str = "https://yxxm6ud97j.execute-api.eu-west-1.amazonaws.com",
    table_name: str = 'dev-tala-financial-url-mappings',
    ttl_days: Optional[int] = None,
    max_retries: int = 5
) -> Dict[str, str]:
    """
    Create a short URL mapping in DynamoDB.

    Args:
        document_type: Type of document ("invoice" or "receipt")
        document_number: Document number (e.g., "INV-AB12-0042")
        s3_bucket: S3 bucket name
        s3_key: S3 object key
        business_id: Business UUID
        api_base_url: API Gateway base URL (e.g., "https://abc123.execute-api.eu-west-1.amazonaws.com")
        table_name: DynamoDB table name
        ttl_days: Optional TTL in days (for auto-cleanup)
        max_retries: Maximum retries for collision resolution

    Returns:
        dict: {
            "short_url": "https://abc123.execute-api.../aB3xY9mK",
            "short_code": "aB3xY9mK",
            "status": "success"
        }

    Raises:
        Exception: If unable to generate unique short code after max_retries
    """
    table = dynamodb.Table(table_name)

    # Try to generate unique short code
    for attempt in range(max_retries):
        short_code = generate_short_code()

        # No collision - create the mapping
        try:
            item = {
                'short_code': short_code,
                'document_type': document_type,
                'document_number': document_number,
                's3_bucket': s3_bucket,
                's3_key': s3_key,
                'business_id': business_id,
                'created_at': datetime.utcnow().isoformat(),
                'accessed_count': 0
            }

            # Add TTL if specified
            if ttl_days:
                ttl_timestamp = int((datetime.utcnow() + timedelta(days=ttl_days)).timestamp())
                item['ttl'] = ttl_timestamp

            table.put_item(
                Item=item,
                ConditionExpression='attribute_not_exists(short_code)'  # Ensure no race condition
            )

            # Construct short URL
            # API Gateway HTTP API format: https://{api-id}.execute-api.{region}.amazonaws.com/{short_code}
            short_url = f"{api_base_url.rstrip('/')}/{short_code}"

            print(f"Created short URL: {short_url} -> {s3_key}")

            return {
                'short_url': short_url,
                'short_code': short_code,
                'status': 'success'
            }

        except dynamodb.meta.client.exceptions.ConditionalCheckFailedException:
            # Race condition - another Lambda created this short_code
            print(f"Race condition for short code: {short_code}, retrying...")
            continue
        except Exception as e:
            print(f"Error creating short URL: {e}")
            raise

    # Failed to generate unique short code after max_retries
    raise Exception(f"Failed to generate unique short code after {max_retries} attempts")


def get_short_url_stats(short_code: str, table_name: str) -> Optional[Dict]:
    """
    Get analytics/stats for a short URL.

    Args:
        short_code: The short code to look up
        table_name: DynamoDB table name

    Returns:
        dict: {
            "short_code": "aB3xY9mK",
            "document_number": "INV-AB12-0042",
            "accessed_count": 5,
            "last_accessed": "2025-10-27T10:30:00",
            "created_at": "2025-10-27T09:00:00"
        }
        or None if not found
    """
    table = dynamodb.Table(table_name)

    try:
        response = table.get_item(Key={'short_code': short_code})
        if 'Item' in response:
            return response['Item']
        return None
    except Exception as e:
        print(f"Error getting short URL stats: {e}")
        return None
