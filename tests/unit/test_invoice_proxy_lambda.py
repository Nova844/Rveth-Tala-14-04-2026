# tests/unit/test_invoice_proxy_lambda.py
import json
import pytest
from unittest.mock import patch, MagicMock
import os

# The import is now absolute and unambiguous
from src.invoice_proxy.app import lambda_handler

@pytest.fixture
def bedrock_event():
    """Provides a mock Bedrock agent event."""
    return {
        "apiPath": "/generate-invoice",
        "httpMethod": "POST",
        "requestBody": {
            "content": {
                "application/json": {
                    "properties": [
                        {"name": "business_id", "value": "123e4567-e89b-12d3-a456-426614174000"},
                        {"name": "invoice_number", "value": "INV-TEST-001"},
                        {"name": "invoice_date", "value": "2024-01-01"},
                        {"name": "due_date", "value": "2024-01-15"},
                        {"name": "business_name", "value": "Proxy Test Biz"},
                        {"name": "customer_name", "value": "Proxy Test Client"},
                        {"name": "line_items", "value": "[]"}, # Bedrock often sends arrays as strings
                        {"name": "total_amount", "value": "150.0"}
                    ]
                }
            }
        }
    }

@patch('src.invoice_proxy.app.get_db_session')  # Mock database
@patch('src.invoice_proxy.app.boto3.client')
@patch('src.invoice_proxy.app.requests.post')
def test_lambda_handler_success(mock_post, mock_boto_client, mock_db_session, bedrock_event, mocker):
    """Tests the happy path for the Lambda proxy."""
    # Mock environment variables
    mocker.patch.dict(os.environ, {
        "INVOICE_SERVICE_URL": "http://fake-apprunner-url.com",
        "DOCUMENTS_BUCKET_NAME": "fake-bucket"
    })

    # Mock database session (return None to skip DB operations in test)
    mock_db_session.return_value.__enter__.return_value = None

    # Mock the response from App Runner
    mock_apprunner_response = MagicMock()
    mock_apprunner_response.status_code = 200
    mock_apprunner_response.content = b'%PDF-fake-content'
    mock_post.return_value = mock_apprunner_response

    # Mock the S3 client and its methods
    mock_s3 = MagicMock()
    mock_s3.generate_presigned_url.return_value = "http://fake-s3-url.com/invoice.pdf"
    mock_boto_client.return_value = mock_s3

    # Invoke the handler
    result = lambda_handler(bedrock_event, None)

    # Assertions
    response_body = json.loads(result['response']['responseBody']['application/json']['body'])

    assert result['response']['httpStatusCode'] == 200
    assert response_body['status'] == 'completed'
    assert response_body['document_number'] == 'INV-TEST-001'
    assert response_body['download_url'] == "http://fake-s3-url.com/invoice.pdf"

    # Check that App Runner was called correctly
    mock_post.assert_called_once()
    # Check that S3 was used correctly
    mock_s3.put_object.assert_called_once()
    assert mock_s3.put_object.call_args[1]['Key'] == 'invoices/INV-TEST-001.pdf'
    mock_s3.generate_presigned_url.assert_called_once()


@patch('src.invoice_proxy.app.get_db_session')  # Mock database
@patch('src.invoice_proxy.app.requests.post')
def test_lambda_handler_app_runner_failure(mock_post, mock_db_session, bedrock_event, mocker):
    """Tests how the Lambda handles an error from the App Runner service."""
    mocker.patch.dict(os.environ, {"INVOICE_SERVICE_URL": "http://fake-apprunner-url.com"})

    # Mock database session
    mock_db_session.return_value.__enter__.return_value = None

    # Mock a failed response from App Runner
    mock_apprunner_response = MagicMock()
    mock_apprunner_response.status_code = 500
    mock_apprunner_response.text = "Internal Server Error"
    mock_post.return_value = mock_apprunner_response

    result = lambda_handler(bedrock_event, None)

    response_body = json.loads(result['response']['responseBody']['application/json']['body'])

    assert result['response']['httpStatusCode'] == 500
    assert "Invoice service error: Internal Server Error" in response_body['error']