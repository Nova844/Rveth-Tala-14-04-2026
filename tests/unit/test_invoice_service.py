# tests/unit/test_invoice_service.py
import os
from jinja2 import Environment, FileSystemLoader
from fastapi.testclient import TestClient

# The import is now absolute and unambiguous
from src.invoice_service.app import app

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, '../../src/invoice_service/templates')

# Setup Jinja2 template environment with an absolute path
template_env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))
print(TEMPLATE_DIR)
print(template_env)

client = TestClient(app)

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "service": "invoice-generator"}

def test_generate_invoice_success():
    invoice_data = {
        "invoice_number": "TEST-001",
        "invoice_date": "2024-01-01",
        "due_date": "2024-01-15",
        "business_name": "Test Corp",
        "customer_name": "Test Client",
        "line_items": [{"description": "Service", "quantity": 1, "unit_price": 100.0, "amount": 100.0}],
        "subtotal": 100.0,
        "total_amount": 100.0
    }
    response = client.post("/generate-invoice", json=invoice_data)
    assert response.status_code == 200
    assert response.headers['content-type'] == 'application/pdf'
    assert response.headers['content-disposition'] == 'attachment; filename=invoice_TEST-001.pdf'

def test_generate_invoice_validation_error():
    # Missing 'total_amount'
    invoice_data = {
        "invoice_number": "TEST-001",
        "invoice_date": "2024-01-01",
        "due_date": "2024-01-15",
        "business_name": "Test Corp",
        "customer_name": "Test Client",
        "line_items": [],
        "subtotal": 0.0,
    }
    response = client.post("/generate-invoice", json=invoice_data)
    assert response.status_code == 422 # Unprocessable Entity