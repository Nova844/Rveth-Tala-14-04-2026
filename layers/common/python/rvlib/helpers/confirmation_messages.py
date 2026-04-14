"""
Confirmation Message Builders for Bedrock Agent Actions.

This module formats user-friendly confirmation messages for different
action types when Bedrock returns control for user confirmation.
"""
from typing import Dict, Any, List
import json

# Currency symbols mapping (from seed_currencies.py)
CURRENCY_SYMBOLS = {
    'NGN': '₦', 'USD': '$', 'GBP': '£', 'EUR': '€', 'KES': 'KSh',
    'DZD': 'DA', 'EGP': 'E£', 'LYD': 'LD', 'MAD': 'MAD', 'SDG': 'SDG', 'TND': 'DT',
    'XOF': 'CFA', 'GHS': '₵', 'GMD': 'D', 'GNF': 'FG', 'CVE': 'Esc', 'LRD': 'L$', 'MRU': 'UM', 'SLL': 'Le',
    'XAF': 'FCFA', 'CDF': 'FC', 'STN': 'Db', 'AOA': 'Kz',
    'BIF': 'FBu', 'DJF': 'Fdj', 'ERN': 'Nfk', 'ETB': 'Br', 'RWF': 'FRw', 'SOS': 'Sh', 'SSP': 'SSP', 'TZS': 'TSh', 'UGX': 'USh',
    'BWP': 'P', 'LSL': 'L', 'MWK': 'MK', 'MZN': 'MT', 'NAD': 'N$', 'ZAR': 'R', 'SZL': 'E', 'ZMW': 'ZK', 'ZWL': 'Z$',
    'KMF': 'CF', 'MGA': 'Ar', 'MUR': '₨', 'SCR': 'SR',
}


def get_currency_symbol(currency_code: str = None) -> str:
    """
    Get the currency symbol for a given currency code.
    
    Args:
        currency_code: ISO 4217 currency code (e.g., 'NGN', 'USD', 'ZAR')
    
    Returns:
        str: Currency symbol (defaults to ₦ for NGN if not specified)
    """
    return CURRENCY_SYMBOLS.get(currency_code or 'NGN', '₦')


def build_confirmation_message(
    action_group: str,
    function_name: str,
    parameters: List[Dict[str, Any]]
) -> str:
    """
    Build a user-friendly confirmation message based on action details.

    Args:
        action_group: The action group name (e.g., "TransactionManagement")
        function_name: The function being called (e.g., "recordTransaction")
        parameters: List of parameter dicts with 'name', 'type', and 'value'

    Returns:
        str: Formatted confirmation message
    """
    # Convert parameters list to dict for easier access
    params = {p['name']: p['value'] for p in parameters}

    # Route to specific formatter based on function
    if function_name == 'recordTransaction':
        return format_transaction_confirmation(params)
    elif function_name == 'generateInvoice':
        return format_invoice_confirmation(params)
    elif function_name == 'generateReceipt':
        return format_receipt_confirmation(params)
    elif function_name == 'createBusiness':
        return format_business_creation_confirmation(params)
    elif function_name == 'updateBusiness':
        return format_business_update_confirmation(params)
    elif function_name == 'updateUserName':
        return format_user_name_confirmation(params)
    elif function_name == 'setInvoiceStartNumber':
        return format_invoice_start_confirmation(params)
    elif function_name == 'batchCreateProducts':
        return format_batch_products_confirmation(params)
    elif function_name == 'handleDocumentAction':
        return format_document_action_confirmation(params)
    else:
        # Generic fallback
        return format_generic_confirmation(function_name, params)


def format_transaction_confirmation(params: Dict[str, Any]) -> str:
    """Format confirmation for transaction recording."""
    amount = params.get('amount', '0')
    classification = params.get('classification_name', 'Unknown')
    txn_type = params.get('transaction_type', 'transaction')
    description = params.get('description', '')
    date = params.get('transaction_date', '')

    # Get currency symbol
    currency_code = params.get('currency_code', 'NGN')
    currency_symbol = get_currency_symbol(currency_code)

    message = f"""I'll record this {txn_type}:
• Amount: {currency_symbol}{float(amount):,.2f}
• Category: {classification}
• Description: {description}
• Date: {date}

Confirm to proceed? (Yes/No)"""

    return message


def format_invoice_confirmation(params: Dict[str, Any]) -> str:
    """Format confirmation for invoice generation."""
    invoice_number = params.get('invoice_number', 'N/A')
    customer = params.get('customer_name', 'Unknown')
    total = params.get('total_amount', 0)
    due_date = params.get('due_date', '')
    line_items = params.get('line_items', [])

    currency_code = params.get('currency_code', 'NGN')
    currency_symbol = get_currency_symbol(currency_code)

    # Format line items
    items_text = ""
    if isinstance(line_items, list):
        for item in line_items:
            desc = item.get('description', '')
            qty = item.get('quantity', 0)
            price = item.get('unit_price', 0)
            amount = item.get('amount', 0)
            items_text += f"\n  - {desc}: {qty} × {currency_symbol}{float(price):,.2f} = {currency_symbol}{float(amount):,.2f}"

    message = f"""I'll create invoice {invoice_number}:
• Customer: {customer}
• Items:{items_text}
• Total: {currency_symbol}{float(total):,.2f}
• Due date: {due_date}

Confirm to generate? (Yes/No)"""

    return message


def format_receipt_confirmation(params: Dict[str, Any]) -> str:
    """Format confirmation for receipt generation."""
    receipt_number = params.get('receipt_number', 'N/A')
    customer = params.get('customer_name', 'Unknown')
    amount = params.get('amount', 0)
    description = params.get('description', '')
    payment_method = params.get('payment_method', 'Cash')

    currency_code = params.get('currency_code', 'NGN')
    currency_symbol = get_currency_symbol(currency_code)

    message = f"""I'll create receipt {receipt_number}:
• Customer: {customer}
• For: {description}
• Amount: {currency_symbol}{float(amount):,.2f}
• Payment: {payment_method}

Confirm to generate? (Yes/No)"""

    return message


def format_business_creation_confirmation(params: Dict[str, Any]) -> str:
    """Format confirmation for business creation."""
    business_name = params.get('business_name', 'Unknown')
    category = params.get('category_code', 'Unspecified')
    currency = params.get('currency', 'NGN')
    location = params.get('location', 'Not specified')
    business_phone = params.get('business_phone', 'Not specified')
    business_email = params.get('business_email', 'Not specified')

    message = f"""I'll create your business:
• Name: {business_name}
• Category: {category}
• Currency: {currency}
• Location: {location}
• Phone: {business_phone}
• Email: {business_email}
"""
    message += """
Confirm to create? (Yes/No)"""

    return message


def format_business_update_confirmation(params: Dict[str, Any]) -> str:
    """Format confirmation for business update."""
    changes = []

    if 'business_name' in params:
        changes.append(f"Name → {params['business_name']}")
    if 'category_code' in params:
        changes.append(f"Category → {params['category_code']}")
    if 'primary_currency' in params:
        changes.append(f"Currency → {params['primary_currency']}")
    if 'location' in params:
        changes.append(f"Location → {params['location']}")
    if 'business_phone' in params:
        changes.append(f"Phone → {params['business_phone']}")
    if 'business_email' in params:
        changes.append(f"Email → {params['business_email']}")

    changes_text = "\n• ".join(changes)

    message = f"""I'll update your business:
• {changes_text}

Confirm changes? (Yes/No)"""

    return message


def format_user_name_confirmation(params: Dict[str, Any]) -> str:
    """Format confirmation for user name update."""
    first_name = params.get('first_name', '')
    last_name = params.get('last_name', '')

    full_name = f"{first_name} {last_name}".strip()

    message = f"""I'll set your name to: {full_name}

Is this correct? (Yes/No)"""

    return message


def format_invoice_start_confirmation(params: Dict[str, Any]) -> str:
    """Format confirmation for setting invoice start number."""
    start_from = params.get('start_from', 1)

    message = f"""I'll set your invoice numbering to start from {start_from}.

Confirm? (Yes/No)"""

    return message


def format_batch_products_confirmation(params: Dict[str, Any]) -> str:
    """Format confirmation/success for batch product creation."""
    products = params.get('products', [])
    count = len(products)
    
    currency_code = params.get('currency_code', 'NGN')
    currency_symbol = get_currency_symbol(currency_code)
    
    # Create a nice summary list (limit to 5 items to avoid huge messages, then summarize)
    items_text = ""
    display_limit = 5
    
    for i, p in enumerate(products[:display_limit]):
        name = p.get('name', 'Unknown')
        price = p.get('unit_price', 0)
        cost = p.get('unit_cost', 0)
        stock = p.get('stock', 0)
        
        items_text += f"\n• *{name}*:\n  - Price: {currency_symbol}{float(price):,.2f}\n  - Cost: {currency_symbol}{float(cost):,.2f}\n  - Stock: {stock}"

    if count > display_limit:
        remaining = count - display_limit
        items_text += f"\n\n... and {remaining} more items."

    message = f"""I'll process this batch of {count} products:
{items_text}

Confirm? (Yes/No)"""

    return message


def format_document_action_confirmation(params: Dict[str, Any]) -> str:
    """
    Format confirmation for unified handleDocumentAction.
    Parses nested JSON in invoice_details or receipt_details.
    """
    action_type = params.get('action_type', '')
    details = {}
    
    try:
        if action_type == 'GENERATE_INVOICE' and 'invoice_details' in params:
            details_str = params['invoice_details']
            # Bedrock might pass it as a JSON string, or if we are testing locally it might be a dict already
            if isinstance(details_str, str):
                details = json.loads(details_str)
            else:
                details = details_str
            return format_invoice_confirmation(details)
            
        elif action_type == 'GENERATE_RECEIPT' and 'receipt_details' in params:
            details_str = params['receipt_details']
            if isinstance(details_str, str):
                details = json.loads(details_str)
            else:
                details = details_str
            return format_receipt_confirmation(details)
            
    except json.JSONDecodeError:
        return f"I'll generate a {action_type.lower().replace('_', ' ')}. (Details parsing failed)\n\nConfirm? (Yes/No)"
        
    # Fallback if types don't match known actions
    return format_generic_confirmation('handleDocumentAction', params)


def format_generic_confirmation(function_name: str, params: Dict[str, Any]) -> str:
    """
    Enhanced confirmation formatter that creates natural, user-friendly messages.
    """
    action_type = params.get('action_type')
    document_key = None
    
    # 1. Handle document actions (Invoice or Receipt)
    if action_type in ["GENERATE_RECEIPT", "GENERATE_INVOICE"]:
        document_key = 'receipt_details' if action_type == 'GENERATE_RECEIPT' else 'invoice_details'

    if action_type and document_key and document_key in params:
        try:
            details_json_string = params[document_key].strip()
            details = json.loads(details_json_string)

            action_title = "receipt" if action_type == "GENERATE_RECEIPT" else "invoice"
            doc_number = details.get('receipt_number') or details.get('invoice_number', 'N/A')
            customer = details.get('customer_name', 'Unknown Customer')
            total_amount = details.get('amount_paid') or details.get('total_amount', 0)
            
            currency_code = details.get('currency_code', 'NGN')
            currency_symbol = get_currency_symbol(currency_code)
            
            try:
                formatted_total = f"{currency_symbol}{total_amount:,.2f}"
            except (ValueError, TypeError):
                formatted_total = str(total_amount)

            # Format line items
            line_items_text = []
            for item in details.get('line_items', []):
                desc = item.get('description', 'Item')
                qty = item.get('quantity', 1)
                item_amount = item.get('amount', 0)
                
                try:
                    formatted_item_amount = f"{currency_symbol}{item_amount:,.2f}"
                except (ValueError, TypeError):
                    formatted_item_amount = str(item_amount)

                line_items_text.append(f"  • {int(qty)}x {desc} - {formatted_item_amount}")
            
            items_list = "\n".join(line_items_text) if line_items_text else "  • No items specified"

            message = f"""I'll create {action_title} {doc_number} for {customer}:

{items_list}

Total: {formatted_total}

Confirm? (Yes/No)"""

            return message

        except json.JSONDecodeError as e:
            print(f"Error decoding document details: {e}. Falling back to generic format.")
            pass

    # 2. Handle product management actions
    if function_name in ['createProduct', 'updateProduct']:
        product_name = params.get('name', 'this product')
        unit_price = params.get('unit_price')
        unit_cost = params.get('unit_cost')
        stock = params.get('stock')
        category = params.get('category')
        
        if function_name == 'createProduct':
            message = f"I'll add {product_name} to your inventory"
        else:
            message = f"I'll update {product_name}"
            
        currency_code = params.get('currency_code', 'NGN')
        currency_symbol = get_currency_symbol(currency_code)
        
        details = []
        if unit_price:
            details.append(f"Selling price: {currency_symbol}{float(unit_price):,.2f}")
        if unit_cost:
            details.append(f"Cost: {currency_symbol}{float(unit_cost):,.2f}")
        if stock is not None:
            details.append(f"Stock: {stock} units")
        if category:
            details.append(f"Category: {category}")
            
        if details:
            message += ":\n• " + "\n• ".join(details)
        
        message += "\n\nConfirm? (Yes/No)"
        return message

    # 3. Generic fallback - make it natural
    # Extract meaningful information
    if 'business_name' in params:
        return f"I'll update your business name to: {params['business_name']}\n\nConfirm? (Yes/No)"
    
    if 'primary_currency' in params:
        return f"I'll change your currency to: {params['primary_currency']}\n\nConfirm? (Yes/No)"
    
    if 'category_code' in params:
        return f"I'll update your business category to: {params['category_code']}\n\nConfirm? (Yes/No)"
    
    if 'location' in params:
        return f"I'll update your location to: {params['location']}\n\nConfirm? (Yes/No)"
    
    # Last resort - show key parameters in a friendly way
    key_params = {k: v for k, v in params.items() if k not in ['business_id', 'user_id', 'action_type']}
    
    if len(key_params) == 1:
        key, value = list(key_params.items())[0]
        return f"I'll update {key.replace('_', ' ')} to: {value}\n\nConfirm? (Yes/No)"
    
    params_list = "\n• ".join([f"{k.replace('_', ' ').title()}: {v}" for k, v in key_params.items()])
    
    message = f"""I'll make these changes:
• {params_list}

Confirm? (Yes/No)"""
    
    return message