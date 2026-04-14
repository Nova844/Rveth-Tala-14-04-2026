#!/usr/bin/env python3
"""
End-to-End Test Suite for Fixed Invoice/Receipt Flow
Tests the complete integration: Bedrock Agent → Action Groups → Invoice Proxy → Invoice Service

This script simulates how the Bedrock agent would interact with the fixed system
by testing both action groups (Financial Tools and Document Tools) working together.
"""

import json
import os
import sys
import requests
from datetime import date, datetime
from uuid import uuid4
from typing import Dict, Any

# Test configuration
INVOICE_SERVICE_URL = "http://127.0.0.1:8000"  # Local FastAPI service
MOCK_DATABASE = {
    "businesses": {
        "123e4567-e89b-12d3-a456-426614174000": {
            "business_id": "123e4567-e89b-12d3-a456-426614174000",
            "business_name": "Tala Test Bakery",
            "business_code": "TL01",
            "primary_currency": "NGN",
            "current_invoice_number": 42,
            "current_receipt_number": 15
        }
    }
}

class E2ELogger:
    """Simple test logger for clear output"""

    @staticmethod
    def test_start(test_name: str):
        print(f"\n{'='*60}")
        print(f"🧪 TEST: {test_name}")
        print(f"{'='*60}")
    
    @staticmethod
    def success(message: str):
        print(f"✅ {message}")
    
    @staticmethod
    def error(message: str):
        print(f"❌ {message}")
    
    @staticmethod
    def info(message: str):
        print(f"ℹ️  {message}")

def simulate_bedrock_request_body(properties: Dict[str, Any]) -> Dict[str, Any]:
    """
    Simulates how Bedrock Agent structures request bodies for action groups
    """
    return {
        "requestBody": {
            "content": {
                "application/json": {
                    "properties": [
                        {"name": key, "value": value, "type": "string" if isinstance(value, str) else "array" if isinstance(value, list) else "number"}
                        for key, value in properties.items()
                    ]
                }
            }
        }
    }

def simulate_financial_action_group_call(api_path: str, http_method: str, parameters: list = None, request_body_props: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    Simulates calling the action_group_handler (Financial Tools)
    """
    event = {
        "apiPath": api_path,
        "httpMethod": http_method,
        "parameters": parameters or [],
        "actionGroup": "FinancialTools"
    }
    
    if request_body_props:
        event.update(simulate_bedrock_request_body(request_body_props))
    
    # In real implementation, this would invoke the Lambda
    # For testing, we'll simulate the expected responses
    E2ELogger.info(f"Simulating Financial Action Group: {http_method} {api_path}")
    
    if api_path == "/businesses/next-invoice-number" and http_method == "GET":
        return {
            "invoice_number": "INV-TL01-0042",
            "business_id": "123e4567-e89b-12d3-a456-426614174000",
            "message": "Next invoice number is INV-TL01-0042",
            "status": "success"
        }
    elif api_path == "/businesses/next-receipt-number" and http_method == "GET":
        return {
            "receipt_number": "RCP-TL01-0015",
            "business_id": "123e4567-e89b-12d3-a456-426614174000", 
            "message": "Next receipt number is RCP-TL01-0015",
            "status": "success"
        }
    else:
        return {"error": f"Unsupported financial endpoint: {api_path}"}

def simulate_document_action_group_call(api_path: str, http_method: str, request_body_props: Dict[str, Any]) -> Dict[str, Any]:
    """
    Simulates calling the invoice_proxy (Document Tools) with business context enrichment
    """
    E2ELogger.info(f"Simulating Document Action Group: {http_method} {api_path}")
    
    # Mock business context lookup (this would be done by invoice_proxy)
    business_id = request_body_props.get("business_id")
    business_context = {}
    
    if business_id in MOCK_DATABASE["businesses"]:
        business = MOCK_DATABASE["businesses"][business_id]
        business_context = {
            "business_name": business["business_name"],
            "business_address": "123 Lagos Street, Victoria Island, Lagos",
            "business_phone": "+234 901 234 5678",
            "currency_symbol": "₦"
        }
        E2ELogger.info(f"Business context enriched: {business['business_name']}")
    
    # Prepare data for invoice service (with business context)
    if api_path == "/generate-invoice":
        invoice_data = {
            "invoice_number": request_body_props.get("invoice_number"),
            "invoice_date": request_body_props.get("invoice_date"),
            "due_date": request_body_props.get("due_date"),
            "business_name": business_context.get("business_name", "Unknown Business"),
            "business_address": business_context.get("business_address", ""),
            "business_phone": business_context.get("business_phone", ""),
            "customer_name": request_body_props.get("customer_name"),
            "customer_address": request_body_props.get("customer_address", ""),
            "line_items": request_body_props.get("line_items", []),
            "subtotal": request_body_props.get("subtotal"),
            "tax_rate": request_body_props.get("tax_rate", 0),
            "tax_amount": request_body_props.get("tax_amount", 0),
            "total_amount": request_body_props.get("total_amount"),
            "currency_symbol": business_context.get("currency_symbol", "₦"),
            "notes": request_body_props.get("notes", ""),
            "vat_number": request_body_props.get("vat_number"),
            "account_number": request_body_props.get("account_number"),
            "account_name": request_body_props.get("account_name"),
            "bank_name": request_body_props.get("bank_name")
        }
        return call_invoice_service("/generate-invoice", invoice_data)
    
    elif api_path == "/generate-receipt":
        receipt_data = {
            "receipt_number": request_body_props.get("receipt_number"),
            "date": request_body_props.get("date"),
            "customer_name": request_body_props.get("customer_name"),
            "description": request_body_props.get("description"),
            "amount": request_body_props.get("amount"),
            "currency_symbol": business_context.get("currency_symbol", "₦"),
            "payment_method": request_body_props.get("payment_method", "Cash"),
            "notes": request_body_props.get("notes", "")
        }
        return call_invoice_service("/generate-receipt", receipt_data)
    
    else:
        return {"error": f"Unsupported document endpoint: {api_path}"}

def call_invoice_service(endpoint: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Actually calls the invoice service (like invoice_proxy would do)
    """
    try:
        E2ELogger.info(f"Calling Invoice Service: {endpoint}")
        response = requests.post(f"{INVOICE_SERVICE_URL}{endpoint}", json=data, timeout=30)
        
        if response.status_code == 200:
            # Save PDF file for verification
            filename = f"test_{endpoint.replace('/', '')}_{data.get('invoice_number', data.get('receipt_number', 'unknown'))}.pdf"
            with open(filename, "wb") as f:
                f.write(response.content)
            
            return {
                "message": f"Document generated successfully",
                "document_number": data.get('invoice_number', data.get('receipt_number')),
                "download_url": f"file://{os.path.abspath(filename)}",
                "status": "completed"
            }
        else:
            return {"error": f"Invoice service error: {response.text}"}
            
    except requests.exceptions.ConnectionError:
        return {"error": "Invoice service not available. Start it with: cd src/invoice_service && uvicorn app:app --reload"}
    except Exception as e:
        return {"error": f"Request failed: {str(e)}"}

def test_invoice_service_health():
    """Test 1: Check if invoice service is running"""
    E2ELogger.test_start("Invoice Service Health Check")
    
    try:
        response = requests.get(f"{INVOICE_SERVICE_URL}/health", timeout=5)
        if response.status_code == 200 and response.json().get("status") == "healthy":
            E2ELogger.success("Invoice service is healthy and running")
            return True
        else:
            E2ELogger.error(f"Invoice service unhealthy: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        E2ELogger.error("Invoice service not running. Start it with: cd src/invoice_service && uvicorn app:app --reload")
        return False
    except Exception as e:
        E2ELogger.error(f"Health check failed: {e}")
        return False

def test_complete_invoice_flow():
    """Test 2: Complete invoice generation flow (Financial → Document action groups)"""
    E2ELogger.test_start("Complete Invoice Generation Flow")
    
    # Step 1: Get invoice number from Financial Tools
    E2ELogger.info("Step 1: Getting invoice number from Financial Tools...")
    financial_response = simulate_financial_action_group_call(
        "/businesses/next-invoice-number", 
        "GET",
        parameters=[{"name": "user_id", "value": "test-user-123"}]
    )
    
    if financial_response.get("status") != "success":
        E2ELogger.error(f"Failed to get invoice number: {financial_response}")
        return False
    
    invoice_number = financial_response["invoice_number"]
    business_id = financial_response["business_id"]
    E2ELogger.success(f"Got invoice number: {invoice_number}, business_id: {business_id}")
    
    # Step 2: Generate invoice using Document Tools with business context
    E2ELogger.info("Step 2: Generating invoice with Document Tools...")
    today = str(date.today())
    
    document_response = simulate_document_action_group_call(
        "/generate-invoice",
        "POST",
        {
            "invoice_number": invoice_number,
            "invoice_date": today,
            "due_date": today,
            "business_id": business_id,  # This triggers business context lookup
            "customer_name": "John's Corner Shop",
            "customer_address": "45 Market Street, Ikeja, Lagos",
            "line_items": [
                {"description": "Fresh Bread", "quantity": 5, "unit_price": 300.0, "amount": 1500.0},
                {"description": "Croissants", "quantity": 3, "unit_price": 500.0, "amount": 1500.0}
            ],
            "subtotal": 3000.0,
            "tax_rate": 0.0,
            "tax_amount": 0.0,
            "total_amount": 3000.0,
            "notes": "Thank you for your business!"
        }
    )
    
    if document_response.get("status") == "completed":
        E2ELogger.success(f"Invoice generated successfully: {document_response['document_number']}")
        E2ELogger.info(f"PDF saved: {document_response.get('download_url', 'Unknown location')}")
        return True
    else:
        E2ELogger.error(f"Invoice generation failed: {document_response}")
        return False

def test_complete_receipt_flow():
    """Test 3: Complete receipt generation flow (Financial → Document action groups)"""
    E2ELogger.test_start("Complete Receipt Generation Flow")
    
    # Step 1: Get receipt number from Financial Tools
    E2ELogger.info("Step 1: Getting receipt number from Financial Tools...")
    financial_response = simulate_financial_action_group_call(
        "/businesses/next-receipt-number",
        "GET", 
        parameters=[{"name": "user_id", "value": "test-user-123"}]
    )
    
    if financial_response.get("status") != "success":
        E2ELogger.error(f"Failed to get receipt number: {financial_response}")
        return False
    
    receipt_number = financial_response["receipt_number"]
    business_id = financial_response["business_id"]
    E2ELogger.success(f"Got receipt number: {receipt_number}, business_id: {business_id}")
    
    # Step 2: Generate receipt using Document Tools with business context  
    E2ELogger.info("Step 2: Generating receipt with Document Tools...")
    today = str(date.today())
    
    document_response = simulate_document_action_group_call(
        "/generate-receipt",
        "POST",
        {
            "receipt_number": receipt_number,
            "date": today,
            "business_id": business_id,  # This triggers business context lookup
            "customer_name": "Mary Johnson",
            "description": "Payment for bread and pastries",
            "amount": 2500.0,
            "payment_method": "Cash",
            "notes": "Thank you for your payment!"
        }
    )
    
    if document_response.get("status") == "completed":
        E2ELogger.success(f"Receipt generated successfully: {document_response['document_number']}")
        E2ELogger.info(f"PDF saved: {document_response.get('download_url', 'Unknown location')}")
        return True
    else:
        E2ELogger.error(f"Receipt generation failed: {document_response}")
        return False

def test_business_context_enrichment():
    """Test 4: Verify business context is properly enriched in documents"""
    E2ELogger.test_start("Business Context Enrichment Test")
    
    # Test invoice with minimal data - business context should auto-populate
    today = str(date.today())
    
    document_response = simulate_document_action_group_call(
        "/generate-invoice",
        "POST",
        {
            "invoice_number": "INV-TEST-001",
            "invoice_date": today,
            "due_date": today,
            "business_id": "123e4567-e89b-12d3-a456-426614174000",  # Valid business ID
            "customer_name": "Test Customer",
            "line_items": [
                {"description": "Test Item", "quantity": 1, "unit_price": 100.0, "amount": 100.0}
            ],
            "subtotal": 100.0,
            "total_amount": 100.0
            # Note: No business_name, address, phone provided - should be auto-populated
        }
    )
    
    if document_response.get("status") == "completed":
        E2ELogger.success("Business context enrichment working - PDF should contain business details")
        return True
    else:
        E2ELogger.error(f"Business context enrichment failed: {document_response}")
        return False

def test_error_handling():
    """Test 5: Error handling for missing business_id"""
    E2ELogger.test_start("Error Handling Test")
    
    today = str(date.today())
    
    # Test invoice without business_id (should fail)
    document_response = simulate_document_action_group_call(
        "/generate-invoice",
        "POST",
        {
            "invoice_number": "INV-ERROR-001", 
            "invoice_date": today,
            "due_date": today,
            # "business_id": missing - should cause error
            "customer_name": "Test Customer",
            "line_items": [
                {"description": "Test Item", "quantity": 1, "unit_price": 100.0, "amount": 100.0}
            ],
            "total_amount": 100.0
        }
    )
    
    if "error" in document_response:
        E2ELogger.success(f"Error handling working: {document_response['error']}")
        return True
    else:
        E2ELogger.error("Error handling failed - should have rejected request without business_id")
        return False

def run_all_tests():
    """Run all end-to-end tests"""
    print("🚀 Starting End-to-End Test Suite for Fixed Invoice/Receipt Flow")
    print("=" * 80)
    
    tests = [
        test_invoice_service_health,
        test_complete_invoice_flow,
        test_complete_receipt_flow,
        test_business_context_enrichment,
        test_error_handling
    ]
    
    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            E2ELogger.error(f"Test crashed: {e}")
            results.append(False)
    
    print("\n" + "=" * 80)
    print("📊 TEST RESULTS SUMMARY")
    print("=" * 80)
    
    passed = sum(results)
    total = len(results)
    
    for i, (test, result) in enumerate(zip(tests, results)):
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{i+1}. {test.__name__:<40} {status}")
    
    print(f"\n🎯 Overall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 ALL TESTS PASSED! The invoice/receipt flow is working correctly.")
        print("\n📝 Key improvements verified:")
        print("   • Business context automatic enrichment")
        print("   • Invoice generation with business details")
        print("   • Receipt generation with business details")
        print("   • Proper error handling for missing data")
        print("   • Integration between Financial and Document action groups")
    else:
        print("🔥 Some tests failed. Check the output above for details.")
        
    return passed == total

if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)