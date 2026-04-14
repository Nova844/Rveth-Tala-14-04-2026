"""
URL Shortener Lambda Function
Handles redirect from short URLs to S3 presigned URLs
"""
import os
import json
import boto3
from datetime import datetime, timedelta

# Initialize clients
dynamodb = boto3.resource('dynamodb')
s3_client = boto3.client('s3')

# Environment variables
TABLE_NAME = os.environ.get('URL_MAPPINGS_TABLE_NAME')
DOCUMENTS_BUCKET = os.environ.get('DOCUMENTS_BUCKET_NAME')

def lambda_handler(event, context):
    """
    Handle short URL redirect requests.

    Expected event from API Gateway HTTP API:
    {
        "rawPath": "/{short_code}",
        "pathParameters": {"short_code": "aB3xY9mK"},
        "requestContext": {...}
    }
    """
    print(f"Received event: {json.dumps(event)}")

    try:
        # Extract short_code from path
        short_code = event.get('pathParameters', {}).get('short_code')

        if not short_code:
            return create_error_response(400, "Missing short_code in path")

        # Look up short_code in DynamoDB
        table = dynamodb.Table(TABLE_NAME)
        response = table.get_item(Key={'short_code': short_code})

        if 'Item' not in response:
            return create_error_response(404, f"Short URL not found: {short_code}")

        item = response['Item']
        print(f"Found mapping: {item}")

        # Extract S3 details
        s3_bucket = item.get('s3_bucket', DOCUMENTS_BUCKET)
        s3_key = item['s3_key']
        document_type = item.get('document_type', 'document')
        document_number = item.get('document_number', 'unknown')

        # Generate fresh S3 presigned URL (5 minutes expiration)
        presigned_url = s3_client.generate_presigned_url(
            'get_object',
            Params={
                'Bucket': s3_bucket,
                'Key': s3_key,
                'ResponseContentType': 'application/pdf'
            },
            ExpiresIn=300  # 5 minutes
        )

        # Update analytics (accessed_count, last_accessed)
        update_analytics(table, short_code)

        # Return 302 redirect to S3 presigned URL
        return {
            'statusCode': 302,
            'headers': {
                'Location': presigned_url,
                'Cache-Control': 'no-cache, no-store, must-revalidate'
            },
            'body': ''
        }

    except Exception as e:
        print(f"Error processing request: {str(e)}")
        import traceback
        traceback.print_exc()
        return create_error_response(500, f"Internal server error: {str(e)}")


def update_analytics(table, short_code):
    """
    Update access analytics for the short URL.
    Increments accessed_count and updates last_accessed timestamp.
    """
    try:
        table.update_item(
            Key={'short_code': short_code},
            UpdateExpression='SET accessed_count = if_not_exists(accessed_count, :zero) + :inc, last_accessed = :timestamp',
            ExpressionAttributeValues={
                ':zero': 0,
                ':inc': 1,
                ':timestamp': datetime.utcnow().isoformat()
            }
        )
        print(f"Updated analytics for {short_code}")
    except Exception as e:
        # Don't fail the request if analytics update fails
        print(f"Warning: Failed to update analytics: {e}")


def create_error_response(status_code, message):
    """Create error response in JSON format."""
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json'
        },
        'body': json.dumps({
            'error': message,
            'status': 'failed'
        })
    }
