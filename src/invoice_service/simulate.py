import requests
from datetime import date

# The URL of your locally running FastAPI service
BASE_URL = "http://127.0.0.1:8000"

def test_health_check():
    """Tests the /health endpoint."""
    print("--- Running: Health Check ---")
    try:
        response = requests.get(f"{BASE_URL}/health")
        if response.status_code == 200 and response.json().get("status") == "healthy":
            print("✅ Health check successful.\n")
            return True
        else:
            print(f"❌ Health check failed. Status: {response.status_code}, Body: {response.text}\n")
            return False
    except requests.exceptions.ConnectionError as e:
        print(f"❌ CONNECTION FAILED: Is the uvicorn server running? ({e})\n")
        return False


def test_happy_path_invoice():
    """Tests a complete and valid invoice generation request."""
    print("--- Running: Happy Path Invoice Generation ---")
    invoice_data = {
        "invoice_date": str(date.today()),
        "due_date": str(date.today()),
        "business_name": "Tala Financials Inc.",
        "business_address": "123 Business Rd, Lagos, Nigeria",
        "business_phone": "+234 800 123 4567",
        "customer_name": "John Doe Enterprises",
        "customer_address": "456 Customer Ave, Abuja, Nigeria",
        "line_items": [
            {"description": "Web Development Services", "quantity": 1, "unit_price": 50000.0, "amount": 50000.0},
            {"description": "Monthly Hosting", "quantity": 3, "unit_price": 5000.0, "amount": 15000.0}
        ],
        "subtotal": 65000.0,
        "tax_rate": 7.5,
        "tax_amount": 4875.0,
        "total_amount": 69875.0,
        "currency_symbol": "₦",
        "notes": "Payment is due within 15 days. Thank you for your business!"
    }
    
    response = requests.post(f"{BASE_URL}/generate-invoice", json=invoice_data)
    
    if response.status_code == 200 and response.headers['content-type'] == 'application/pdf':
        with open("happy_path_invoice.pdf", "wb") as f:
            f.write(response.content)
        print("✅ Happy path test successful. PDF saved as 'happy_path_invoice.pdf'.\n")
        return True
    else:
        print(f"❌ Happy path test failed. Status: {response.status_code}, Body: {response.text}\n")
        return False


def test_minimal_data_invoice():
    """Tests an invoice with only the required fields."""
    print("--- Running: Minimal Data Invoice Generation ---")
    invoice_data = {
        "invoice_date": str(date.today()),
        "due_date": str(date.today()),
        "business_name": "My Corner Shop",
        "customer_name": "Jane Smith",
        "line_items": [
            {"description": "Bread", "quantity": 3, "unit_price": 500.0, "amount": 1500.0}
        ],
        "subtotal": 1500.0,
        "total_amount": 1500.0
    }
    
    response = requests.post(f"{BASE_URL}/generate-invoice", json=invoice_data)
    
    if response.status_code == 200 and response.headers['content-type'] == 'application/pdf':
        with open("minimal_data_invoice.pdf", "wb") as f:
            f.write(response.content)
        print("✅ Minimal data test successful. PDF saved as 'minimal_data_invoice.pdf'.\n")
        return True
    else:
        print(f"❌ Minimal data test failed. Status: {response.status_code}, Body: {response.text}\n")
        return False


def test_bad_request():
    """Tests a request missing a required field."""
    print("--- Running: Bad Request (Missing total_amount) ---")
    invoice_data = {
        "invoice_date": str(date.today()),
        "due_date": str(date.today()),
        "business_name": "My Corner Shop",
        "customer_name": "Jane Smith",
        "line_items": [],
        "subtotal": 0.0
        # "total_amount" is missing
    }

    response = requests.post(f"{BASE_URL}/generate-invoice", json=invoice_data)
    
    if response.status_code == 422: # 422 Unprocessable Entity is what FastAPI returns for validation errors
        print("✅ Bad request test successful. Received expected 422 error.")
        print(f"   Error detail: {response.json()['detail'][0]['msg']}\n")
        return True
    else:
        print(f"❌ Bad request test failed. Expected 422, but got {response.status_code}\n")
        return False


def test_invoice_with_all_options():
    """Tests an invoice with all optional fields, including bank and VAT."""
    print("--- Running: Full Invoice with Bank/VAT Details ---")
    invoice_data = {
        "invoice_date": str(date.today()),
        "due_date": str(date.today()),
        "business_name": "Tala Financials Inc.",
        "business_address": "123 Business Rd, Lagos, Nigeria",
        "customer_name": "John Doe Enterprises",
        "line_items": [{"description": "Consulting", "quantity": 10, "unit_price": 10000.0, "amount": 100000.0}],
        "subtotal": 100000.0,
        "total_amount": 100000.0,
        "vat_number": "VAT-123-456",
        "account_number": "1234567890",
        "account_name": "Tala Financials Inc.",
        "bank_name": "First Bank of Nigeria",
        "notes": "Payment is due within 15 days. Thank you for your business!"
    }
    
    response = requests.post(f"{BASE_URL}/generate-invoice", json=invoice_data)
    
    if response.status_code == 200:
        with open("full_details_invoice.pdf", "wb") as f:
            f.write(response.content)
        print("✅ Full details test successful. PDF saved as 'full_details_invoice.pdf'.\n")
        return True
    else:
        print(f"❌ Full details test failed. Status: {response.status_code}, Body: {response.text}\n")
        return False

def test_invoice_partial_bank_details_fails():
    """Tests that providing only some bank details causes a validation error."""
    print("--- Running: Partial Bank Details (Failure Expected) ---")
    invoice_data = {
        "invoice_number": "INV-2024-005",
        "invoice_date": str(date.today()),
        "due_date": str(date.today()),
        "business_name": "Test Co.",
        "customer_name": "Failing Test",
        "line_items": [],
        "total_amount": 0.0,
        "account_number": "1234567890"  # Missing account_name and bank_name
    }

    response = requests.post(f"{BASE_URL}/generate-invoice", json=invoice_data)
    
    if response.status_code == 422:
        print("✅ Partial bank details test successful. Received expected 422 error.")
        print(f"   Error detail: {response.json()['detail']}\n")
        return True
    else:
        print(f"❌ Partial bank details test failed. Expected 422, but got {response.status_code}\n")
        return False

if __name__ == "__main__":
    print("Starting Invoice Service Simulation...\n")
    results = [
        test_health_check(),
        test_happy_path_invoice(),
        test_minimal_data_invoice(),
        test_bad_request(),
        test_invoice_with_all_options(),         
        test_invoice_partial_bank_details_fails()
    ]
    
    if all(results):
        print("🎉 All simulation tests passed!")
    else:
        print("🔥 Some simulation tests failed.")