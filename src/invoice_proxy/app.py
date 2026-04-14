# src/invoice_proxy/app.py
"""
Lambda proxy for Invoice Service on App Runner
Enhanced with business context lookup, receipt generation, and Unified Schema Routing
"""
import json, time, os
import boto3
import requests
from typing import Dict, Any, Optional
import json
import xml.etree.ElementTree as ET
from decimal import Decimal

# Add database support
try:
    from rvlib.database import get_db_session
    from rvlib.models import Business, Invoice, Receipt, Transaction, Classification
    from rvlib.services.product_service import ProductService
    from rvlib.services.business_service import BusinessService
    from rvlib.services.url_shortener import create_short_url
    from datetime import datetime
    from decimal import Decimal
except ImportError:
    print("Warning: rvlib not available - business context lookup disabled")
    get_db_session = None
    Business = None
    Invoice = None
    Receipt = None
    Transaction = None
    Classification = None
    BusinessService = None
    create_short_url = None

# Environment variables
INVOICE_SERVICE_URL = os.environ.get('INVOICE_SERVICE_URL')
URL_MAPPINGS_TABLE_NAME = os.environ.get('URL_MAPPINGS_TABLE_NAME')
URL_SHORTENER_API_ENDPOINT = os.environ.get('URL_SHORTENER_API_ENDPOINT')
RESPONSE_HANDLER_LAMBDA = os.environ.get("RESPONSE_HANDLER_LAMBDA_NAME")

# --- ROUTING CONSTANTS ---
ACTION_TYPE_MAP = {
    "GENERATE_INVOICE": "/generate-invoice",
    "GENERATE_RECEIPT": "/generate-receipt",
    "UPLOAD_LOGO": "/upload-logo"
}

# --- NEW ROBUST PARSING LOGIC ---

def _parse_java_map_string(s: str) -> Dict[str, Any]:
    """
    Parses a Java/Kotlin-style map string like:
    {date=2026-01-17, amount_paid=61000, line_items=[{amount=1000, quantity=2}]}
    into a Python dict.
    """
    import re
    
    s = s.strip()
    if not s.startswith('{') or not s.endswith('}'):
        return {}
    
    # Remove outer braces
    s = s[1:-1].strip()
    
    result = {}
    
    # Custom parser to handle nested structures
    def parse_value(val: str):
        val = val.strip()
        
        # Handle nested array
        if val.startswith('[') and val.endswith(']'):
            inner = val[1:-1].strip()
            if not inner:
                return []
            
            # Parse array of objects
            items = []
            depth = 0
            current = ""
            for char in inner:
                if char == '{':
                    depth += 1
                    current += char
                elif char == '}':
                    depth -= 1
                    current += char
                    if depth == 0:
                        parsed_item = _parse_java_map_string(current.strip())
                        if parsed_item:
                            items.append(parsed_item)
                        current = ""
                elif char == ',' and depth == 0:
                    # Skip comma between array items
                    continue
                else:
                    current += char
            return items
        
        # Handle nested object
        if val.startswith('{') and val.endswith('}'):
            return _parse_java_map_string(val)
        
        # Handle numbers
        if re.match(r'^-?\d+\.?\d*$', val):
            if '.' in val:
                return float(val)
            return int(val)
        
        # Handle booleans
        if val.lower() == 'true':
            return True
        if val.lower() == 'false':
            return False
        
        # Handle null
        if val.lower() == 'null':
            return None
        
        # Return as string (already unquoted in Java format)
        return val
    
    # Parse key=value pairs, handling nested structures
    i = 0
    while i < len(s):
        # Find key
        eq_pos = s.find('=', i)
        if eq_pos == -1:
            break
        
        key = s[i:eq_pos].strip()
        if key.startswith(','):
            key = key[1:].strip()
        
        # Find value (could be nested)
        val_start = eq_pos + 1
        depth = 0
        bracket_depth = 0
        val_end = val_start
        
        for j in range(val_start, len(s)):
            char = s[j]
            if char == '{':
                depth += 1
            elif char == '}':
                depth -= 1
            elif char == '[':
                bracket_depth += 1
            elif char == ']':
                bracket_depth -= 1
            elif char == ',' and depth == 0 and bracket_depth == 0:
                val_end = j
                break
        else:
            val_end = len(s)
        
        val_str = s[val_start:val_end].strip()
        result[key] = parse_value(val_str)
        
        i = val_end + 1
    
    return result


def parse_bedrock_request_body(event: Dict[str, Any]) -> Dict[str, Any]:
    """
    Parses the Bedrock Agent request body. 
    Robustly handles JSON strings, XML strings, OR Java-style map strings provided by the LLM.
    """
    rb = event.get("requestBody", {})
    content = rb.get("content", {}).get("application/json", {})
    
    # Format 1: Properties List
    if "properties" in content:
        parsed_body = {}
        for prop in content["properties"]:
            key = prop.get("name")
            value = prop.get("value")
            
            # Logic for nested objects (invoice_details)
            if prop.get("type") == "object" and isinstance(value, str):
                clean_value = value.strip()
                parsed_nested = None

                # SANITIZATION: Remove LLM artifacts
                clean_value = _sanitize_llm_json_string(clean_value)

                # 1. Try JSON parsing
                try:
                    parsed_nested = json.loads(clean_value)
                except json.JSONDecodeError:
                    # 2. If JSON fails, Try XML parsing
                    if clean_value.startswith("<"):
                        print(f"Detected XML for {key}, attempting XML parse...")
                        parsed_nested = _parse_xml_to_dict(clean_value)
                        
                        # Fix for XML/JSON structure: ensure line_items is a list
                        if isinstance(parsed_nested, dict) and 'line_items' in parsed_nested:
                             li = parsed_nested['line_items']
                             # Case 1: <line_items><item>...</item></line_items> (XML style array wrapper)
                             if isinstance(li, dict) and 'item' in li:
                                 li = li['item']
                             
                             # Case 2: Single item (dict) or extracted list
                             if not isinstance(li, list):
                                 li = [li]
                                 
                             parsed_nested['line_items'] = li
                    # 3. If not XML, try Java-style map parsing {key=value}
                    elif clean_value.startswith("{") and "=" in clean_value:
                        print(f"Detected Java-style map for {key}, attempting Java map parse...")
                        parsed_nested = _parse_java_map_string(clean_value)
                    
                    if not parsed_nested:
                        print(f"Warning: Failed to parse {key} as JSON, XML, or Java map.")

                if parsed_nested:
                    value = parsed_nested
            
            parsed_body[key] = value
        return parsed_body

    # Format 2 & 3 (Legacy/Direct) - Keep existing logic
    if "body" in content:
        try:
            return json.loads(content["body"])
        except:
            return {}

    if event.get("body"):
        try:
            return json.loads(event["body"]) if isinstance(event["body"], str) else event["body"]
        except:
            return {}
            
    return {}

def _sanitize_llm_json_string(s: str) -> str:
    """
    Cleans up common LLM artifacts from a JSON string.
    Removes trailing XML tags like </receipt_details>, </invoke>, etc.
    If the string starts with {, attempts to find the matching closing }.
    """
    s = s.strip()
    
    # 1. Remove known closing tags
    import re
    s = re.sub(r'</[a-zA-Z0-9_]+>\s*$', '', s) # Remove single trailing tag
    s = re.sub(r'</[a-zA-Z0-9_]+>\s*</[a-zA-Z0-9_]+>\s*$', '', s) # Remove double trailing tags
    s = re.sub(r'</invoke>\s*$', '', s, flags=re.IGNORECASE)
    
    # 2. If it looks like a JSON object, finding the last '}' might be safer
    if s.startswith('{'):
        last_brace = s.rfind('}')
        if last_brace != -1:
            return s[:last_brace+1]
            
    return s

def _parse_unified_body(event: Dict[str, Any], nested_key: str = None) -> Dict[str, Any]:
    """
    Uses the robust parser to get the body, then flattens nested details.
    """
    parsed = parse_bedrock_request_body(event)
    
    if not parsed:
        return {}

    # If this is the new schema with a specific nested key (e.g., 'invoice_details')
    if nested_key and nested_key in parsed:
        details = parsed.get(nested_key)
        
        # Double check if details is still a string (in case parser missed it)
        if isinstance(details, str):
            clean_value = details.strip()
            
            # SANITIZATION: Remove LLM artifacts
            clean_value = _sanitize_llm_json_string(clean_value)

            try:
                details = json.loads(clean_value)
            except json.JSONDecodeError:
                # Try XML parsing if JSON fails
                if clean_value.startswith("<"):
                    print(f"Warning: Failed to parse nested JSON for {nested_key}, trying XML...")
                    details = _parse_xml_to_dict(clean_value)
                    
                    # Fix for XML/JSON structure: ensure line_items is a list
                    if isinstance(details, dict) and 'line_items' in details:
                        li = details['line_items']
                        # Case 1: <line_items><item>...</item></line_items>
                        if isinstance(li, dict) and 'item' in li:
                            li = li['item']
                        
                        # Case 2: Single item (dict) or extracted list
                        if not isinstance(li, list):
                            li = [li]
                            
                        details['line_items'] = li
                # Try Java-style map parsing {key=value}
                elif clean_value.startswith("{") and "=" in clean_value:
                    print(f"Detected Java-style map for {nested_key}, attempting Java map parse...")
                    details = _parse_java_map_string(clean_value)
                else:
                    print(f"Warning: Failed to parse {nested_key} as JSON, XML, or Java map: {clean_value[:100]}...")
                    details = {}
                
        # Merge root fields (like business_id) with the nested details
        merged = parsed.copy()
        if isinstance(details, dict):
            merged.update(details)
            
        return merged
    
    return parsed

def _extract_api_path_from_payload(event: Dict[str, Any]) -> str:
    """
    Determines the logical api_path using the robust parser.
    """
    # 1. Parse body to find action_type
    parsed_body = parse_bedrock_request_body(event)
    action_type = parsed_body.get("action_type")

    # 2. Map Action Type to Internal Path
    if action_type in ACTION_TYPE_MAP:
        return ACTION_TYPE_MAP[action_type]
            
    # 3. Fallback: Check existing apiPath or Query Params
    qs = event.get("queryStringParameters") or {}
    
    # If explicit legacy apiPath exists in body
    legacy_path = parsed_body.get("apiPath") or parsed_body.get("api_path")
    if legacy_path: 
        return legacy_path

    # If in query string
    if qs.get("apiPath") or qs.get("api_path"):
        return qs.get("apiPath") or qs.get("api_path")

    # If falling back to event['apiPath'] but it's the generic "/document", 
    # and we failed to find an action_type, we return generic (which causes error)
    # otherwise we return the specific event path
    return event.get("apiPath", "")

def _parse_xml_to_dict(xml_string: str) -> dict:
    """
    Parses an XML string (even with multiple root nodes) into a dictionary.
    """
    try:
        # Wrap in a dummy root tag because the LLM sent multiple top-level tags
        wrapped_xml = f"<root>{xml_string}</root>"
        root = ET.fromstring(wrapped_xml)

        result = {}
        for child in root:
            # Recursive function to parse children
            child_data = _xml_element_to_data(child)
            
            # Handle lists (like line_items/item)
            if child.tag in result:
                if isinstance(result[child.tag], list):
                    result[child.tag].append(child_data)
                else:
                    result[child.tag] = [result[child.tag], child_data]
            else:
                result[child.tag] = child_data
        return result
    except Exception as e:
        print(f"XML Parsing failed: {e}")
        return {}

def _xml_element_to_data(element):
    """Recursively converts an XML element to a dict or value."""
    # If the element has children, recurse
    if len(element) > 0:
        out = {}
        for child in element:
            val = _xml_element_to_data(child)
            # Handle repeated tags (arrays) like <item> inside <line_items>
            if child.tag in out:
                if isinstance(out[child.tag], list):
                    out[child.tag].append(val)
                else:
                    out[child.tag] = [out[child.tag], val]
            else:
                out[child.tag] = val
        return out
    
    # If no children, return text value
    return element.text

# --- HANDLERS ---

def upload_logo(event: Dict[str, Any], api_path: str, http_method: str, action_group: str) -> Dict[str, Any]:
    """
    Stub for /upload-logo.
    """
    # Extract data using the new logo_details key if present
    # This logic isn't used in your provided log, but updated for consistency
    return create_error_response(
        "🚧 /upload-logo is not implemented yet.",
        api_path,
        http_method,
        action_group
    )


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Async pattern:
      - If not _async_worker: send immediate ack to Bedrock + fire-and-forget a self-invoke with _async_worker=True
      - If _async_worker: do the real work (generate_* / get_documents) and then respond_async()
    """
    print(f"Received event: {json.dumps(event)}")

    http_method = event.get('httpMethod', '')

    # Capture raw API Path for response matching (Bedrock Requirement)
    raw_api_path = event.get('apiPath', '')
    
    # Use the new robust extraction logic for INTERNAL routing
    api_path = _extract_api_path_from_payload(event)
    print(f"Resolved API Path (Internal): {api_path}, Raw API Path (Bedrock): {raw_api_path}")

    is_worker = bool(event.get("_async_worker"))
    session_id = _get_session_id(event)
    
    # Extract Action Group from event (default to 'DocumentActions' if missing)
    action_group = event.get('actionGroup', 'DocumentActions')

    # --- NORMALIZE GET → /fetch-document & make it always sync (no async worker) ---
    if http_method == 'GET':
        return get_documents(event, api_path, http_method, action_group)

    # --- WORKER PATH: do the heavy work then notify (for POST flows) ---
    if is_worker:
        try:
            if api_path == '/generate-invoice' and http_method == 'POST':
                resp = generate_invoice(event, api_path, http_method, action_group)
            elif api_path == '/generate-receipt' and http_method == 'POST':
                resp = generate_receipt(event, api_path, http_method, action_group)
            elif api_path == '/upload-logo' and http_method == 'POST':
                resp = upload_logo(event, api_path, http_method, action_group)
            else:
                resp = create_error_response(f"Unsupported path: {api_path}", api_path, http_method, action_group)

            # Try to extract enriched body (with whatsapp envelope)
            try:
                body_str = (resp or {}).get("response", {}) \
                                      .get("responseBody", {}) \
                                      .get("application/json", {}) \
                                      .get("body", "{}")
                payload = json.loads(body_str) if isinstance(body_str, str) else (body_str or {})
            except Exception:
                payload = {}

            wa = (payload or {}).get("whatsapp") or {}
            wa_text = wa.get("text")
            wa_media = payload.get("download_url")

            if session_id and (wa_text or wa_media):
                correlation_id = f"{api_path.strip('/').replace('/', '-')}-{int(time.time())}"
                respond_async(session_id=session_id, text=wa_text or "", media_url=wa_media, correlation_id=correlation_id)
            else:
                print(f"respond_async skipped: session_id={session_id}, has_text={bool(wa_text)}, has_media={bool(wa_media)}, payload={payload}")

            return {"statusCode": 202, "body": "ok"}

        except Exception as e:
            print(f"Worker error: {e}")
            import traceback; traceback.print_exc()
            if session_id:
                respond_async(session_id, "❌ Sorry, I couldn’t complete that task. Please try again.", None)
            return {"statusCode": 500, "body": "error"}

    # --- ACK PATH (POST only) ---
    try:
        ack_text = _ack_text_for(api_path)
        ack_payload = {"message": ack_text, "status": "accepted"}
        # IMPORTANT: Use raw_api_path for the response to match Bedrock's expectation!
        ack_resp = create_success_response(ack_payload, raw_api_path, http_method, action_group)

        try:
            payload = dict(event)
            payload["_async_worker"] = True
            lambda_client = boto3.client("lambda")
            lambda_client.invoke(
                FunctionName=context.invoked_function_arn,
                InvocationType="Event",  # async
                Payload=json.dumps(payload).encode("utf-8")
            )
            print("Dispatched async worker invocation with payload: ", payload)
        except Exception as dispatch_err:
            print(f"Failed to dispatch async worker: {dispatch_err}")

        return ack_resp

    except Exception as e:
        print(f"Error: {str(e)}")
        import traceback; traceback.print_exc()
        # IMPORTANT: Use raw_api_path even for errors to satisfy Bedrock
        return create_error_response(str(e), raw_api_path, http_method, action_group)

def _get_session_id(event: dict) -> str | None:
    return event.get("sessionAttributes", {}).get("user_session_id") or event.get("sessionId")

def _ack_text_for(api_path: str) -> str:
    if api_path == "/generate-invoice":
        return "👍 Got it — generating your invoice now."
    if api_path == "/generate-receipt":
        return "👍 Got it — recording your receipt now."
    if api_path == "/documents":
        return "🔎 Got it — fetching your documents."
    return "✅ Working on it."

def _is_url(s: str) -> bool:
    if not s or not isinstance(s, str): 
        return False
    return s.startswith("http://") or s.startswith("https://")

def _pick_media_url(download_url: str | None) -> str | None:
    return download_url if _is_url(download_url or "") else None

def _fmt_currency_symbol_or_code(symbol_or_code: str | None) -> str:
    return symbol_or_code or "₦"

def _build_whatsapp_for_invoice(data: dict) -> dict:
    inv = data.get("document_number") or data.get("invoice_number") or "invoice"
    amt = data.get("total_amount") or data.get("amount") or data.get("amount_paid")
    cur = _fmt_currency_symbol_or_code(data.get("currency_symbol"))
    due = data.get("due_date")
    cust = data.get("customer_name")
    url = _pick_media_url(data.get("download_url"))

    parts = []
    parts.append(f"✅ Invoice {inv} created.")
    if cust: parts.append(f"Customer: {cust}")
    if amt is not None: parts.append(f"Total: {cur} {amt}")
    if due: parts.append(f"Due: {due}")
    
    # Append URL so it's included in agent output, then extracted by webhook
    if url: parts.append(url)
    
    text = "|||".join(parts)

    return {"text": text, "media_url": url}

def _build_whatsapp_for_receipt(data: dict) -> dict:
    rcp = data.get("document_number") or data.get("receipt_number") or "receipt"
    amt = data.get("amount") or data.get("total_amount") or data.get("amount_paid")
    cur = _fmt_currency_symbol_or_code(data.get("currency_symbol"))
    pm  = data.get("payment_method")
    inv = data.get("linked_invoice")
    url = _pick_media_url(data.get("download_url"))

    parts = []
    parts.append(f"✅ Receipt {rcp} recorded.")
    if amt is not None: parts.append(f"Amount: {cur} {amt}")
    if pm: parts.append(f"Method: {pm}")
    if inv: parts.append(f"Applied to invoice: {inv}")
    
    # Append URL so it's included in agent output, then extracted by webhook
    if url: parts.append(url)
    
    text = "|||".join(parts)

    return {"text": text, "media_url": url}

def _build_whatsapp_for_documents(data: dict) -> dict:
    docs = data.get("documents") or []
    count = data.get("total_count", 0)
    url = None

    if docs:
        top = docs[:3]
        lines = [f"📄 Found {count} document(s):"]
        for d in top:
            num   = d.get("document_number") or d.get("document_id")
            dtype = d.get("document_type", "").capitalize()
            date  = d.get("date")
            total = d.get("total_amount")
            cur   = _fmt_currency_symbol_or_code(d.get("currency_symbol"))
            bits = [dtype, str(num) if num else ""]
            if date:  bits.append(f"({date})")
            if total is not None: bits.append(f"- {cur} {total}")
            lines.append(" • " + " ".join([b for b in bits if b]))

        first_url = (top[0].get("download_url") if top else None)
        url = _pick_media_url(first_url)
        if count > 3:
            lines.append(f"…and {count-3} more.")
            
        # Append URL so it's included in agent output, then extracted by webhook
        if url: lines.append(url)
            
        text = "|||".join(lines)
    else:
        text = "No matching documents found."

    return {"text": text, "media_url": url}

def _attach_whatsapp_envelope(api_path: str, body_dict: dict) -> dict:
    whatsapp = None
    try:
        if api_path == "/generate-invoice":
            whatsapp = _build_whatsapp_for_invoice(body_dict)
        elif api_path == "/generate-receipt":
            whatsapp = _build_whatsapp_for_receipt(body_dict)
        elif api_path == "/documents":
            whatsapp = _build_whatsapp_for_documents(body_dict)
    except Exception as e:
        print(f"whatsapp formatting error: {e}")

    out = dict(body_dict)
    if whatsapp:
        out["whatsapp"] = whatsapp
    return out

def respond_async(session_id: str, text: str, media_url: Optional[str], correlation_id: str = None):
    lambda_client = boto3.client("lambda")
    if not (RESPONSE_HANDLER_LAMBDA and session_id):
        print("Response Lambda not configured; skipping async notify")
        return

    payload = {
        "to": str(session_id).replace("whatsapp:", ""),
        "message": text,
        "media_url": media_url,
        "correlation_id": correlation_id or "",
    }

    try:
        lambda_client.invoke(
            FunctionName=RESPONSE_HANDLER_LAMBDA,
            InvocationType="Event",
            Payload=json.dumps(payload).encode("utf-8"),
        )
        print(f"Async notify triggered → {RESPONSE_HANDLER_LAMBDA} for {session_id}")
    except Exception as e:
        print(f"Response Lambda invoke failed: {e}")

def get_or_create_income_classification(session, business_id: str):
    if not Classification:
        return None
    income_class = session.query(Classification).filter(
        Classification.business_id == business_id,
        Classification.name == 'Sales',
        Classification.type == 'Income'
    ).first()

    if not income_class:
        income_class = Classification(
            business_id=business_id,
            name='Sales',
            type='Income',
            is_active=True
        )
        session.add(income_class)
        session.flush()
    return income_class

def get_business_context(business_id: str) -> Dict[str, Any]:
    if not get_db_session or not Business:
        print("Warning: Database access not available")
        return {}
    try:
        with get_db_session() as session:
            business = session.query(Business).filter(Business.business_id == business_id).first()
            if not business:
                print(f"Business not found: {business_id}")
                return {}
            
            currency_symbols = {
                'NGN': '₦', 'USD': '$', 'EUR': '€', 'GBP': '£', 'KES': 'KSh',
                'DZD': 'DA', 'EGP': 'E£', 'LYD': 'LD', 'MAD': 'MAD', 'SDG': 'SDG', 'TND': 'DT',
                'XOF': 'CFA', 'GHS': '₵', 'GMD': 'D', 'GNF': 'FG', 'CVE': 'Esc', 'LRD': 'L$', 'MRU': 'UM', 'SLL': 'Le',
                'XAF': 'FCFA', 'CDF': 'FC', 'STN': 'Db', 'AOA': 'Kz',
                'BIF': 'FBu', 'DJF': 'Fdj', 'ERN': 'Nfk', 'ETB': 'Br', 'RWF': 'FRw', 'SOS': 'Sh', 'SSP': 'SSP', 'TZS': 'TSh', 'UGX': 'USh',
                'BWP': 'P', 'LSL': 'L', 'MWK': 'MK', 'MZN': 'MT', 'NAD': 'N$', 'ZAR': 'R', 'SZL': 'E', 'ZMW': 'ZK', 'ZWL': 'Z$',
                'KMF': 'CF', 'MGA': 'Ar', 'MUR': '₨', 'SCR': 'SR'
            }
            return {
                'business_name': business.business_name,
                'business_address': business.location,
                'business_phone': business.business_phone,
                'business_email': business.business_email,
                'currency_symbol': currency_symbols.get(business.primary_currency, business.primary_currency),
                'primary_currency': business.primary_currency,
                'logo_url': business.logo_url if hasattr(business, 'logo_url') else None
            }
    except Exception as e:
        print(f"Error fetching business context: {e}")
        import traceback; traceback.print_exc()
        return {}

def generate_invoice(event: Dict[str, Any], api_path: str, http_method: str, action_group: str) -> Dict[str, Any]:
    """
    Forward invoice generation request to invoice_service.
    Invoice number generation, DB records, and transactions are now handled by invoice_service.
    """
    request_body = _parse_unified_body(event, "invoice_details")
    print(f"Parsed invoice request: {json.dumps(request_body, indent=2, default=str)}")

    # Get business context
    business_id = request_body.get('business_id')
    if not business_id:
        return create_error_response("business_id is required for invoice generation", api_path, http_method, action_group)

    business_context = get_business_context(business_id)
    currency_code = request_body.get('currency_code') or business_context.get('primary_currency', 'NGN')
    currency_symbol = business_context.get('currency_symbol', '₦')

    # Calculate totals
    try:
        subtotal = float(request_body.get("subtotal_amount") or 0)
        tax_amount = float(request_body.get("tax_amount") or 0)
        discount_amount = float(request_body.get("discount_amount") or 0)
        tax_rate = float(request_body.get("tax_rate") or 0)
        total_amount = subtotal + tax_amount - discount_amount
        if total_amount < 0:
            total_amount = 0.0
    except Exception as e:
        print(f"Error calculating invoice totals: {e}")
        return create_error_response("Invalid monetary values provided", api_path, http_method, action_group)

    # Prepare data for invoice_service (no invoice_number - it will be generated there)
    invoice_data = {
        "business_id": business_id,
        "invoice_date": request_body.get('invoice_date'),
        "due_date": request_body.get('due_date'),
        "business_name": business_context.get('business_name') or request_body.get('business_name', 'Unknown Business'),
        "business_address": business_context.get('business_address') or request_body.get('business_address', ''),
        "business_email": business_context.get('business_email') or request_body.get('business_email', ''),
        "business_phone": business_context.get('business_phone') or request_body.get('business_phone', ''),
        "logo_url": business_context.get('logo_url'),
        "customer_name": request_body.get('customer_name'),
        "customer_address": request_body.get('customer_address', ''),
        "customer_email": request_body.get('customer_email'),
        "customer_phone": request_body.get('customer_phone'),
        "line_items": request_body.get('line_items', []),
        "notes": request_body.get('notes', ''),
        "currency_symbol": currency_symbol,
        "currency_code": currency_code,
        "subtotal": subtotal,
        "tax_rate": tax_rate,
        "tax_amount": tax_amount,
        "discount_amount": discount_amount,
        "total_amount": total_amount,
        "vat_number": request_body.get('vat_number'),
        "account_number": request_body.get('account_number'),
        "account_name": request_body.get('account_name'),
        "bank_name": request_body.get('bank_name'),
    }

    print(f"Sending to invoice_service: {json.dumps(invoice_data, indent=2)}")

    try:
        response = requests.post(
            f"{INVOICE_SERVICE_URL}/generate-invoice",
            json=invoice_data,
            timeout=30
        )

        if response.status_code != 200:
            return create_error_response(f"Invoice service error: {response.text}", api_path, http_method, action_group)

        # Extract document info from response headers
        invoice_number = response.headers.get('X-Document-Number', 'INV-UNKNOWN')
        invoice_id = response.headers.get('X-Document-Id')
        
        print(f"Invoice generated: {invoice_number} (ID: {invoice_id})")

        # Upload PDF to S3
        s3_url = upload_to_s3(response.content, 'invoices', invoice_number, business_id)

        return create_success_response({
            "message": f"Invoice {invoice_number} generated successfully",
            "document_number": invoice_number,
            "invoice_id": invoice_id,
            "download_url": s3_url,
            "total_amount": total_amount,
            "currency_symbol": currency_symbol,
            "status": "completed"
        }, api_path, http_method, action_group)

    except Exception as e:
        print(f"Error generating invoice: {e}")
        import traceback; traceback.print_exc()
        return create_error_response(f"Failed to generate invoice: {str(e)}", api_path, http_method, action_group)

def generate_receipt(event: Dict[str, Any], api_path: str, http_method: str, action_group: str) -> Dict[str, Any]:
    """
    Forward receipt generation request to invoice_service.
    Receipt number generation, DB records, and transactions are now handled by invoice_service.
    """
    request_body = _parse_unified_body(event, "receipt_details")
    print(f"Parsed receipt request: {json.dumps(request_body, indent=2, default=str)}")

    business_id = request_body.get('business_id')
    if not business_id:
        return create_error_response("business_id is required for receipt generation", api_path, http_method, action_group)

    business_context = get_business_context(business_id)
    currency_code = request_body.get('currency_code') or business_context.get('primary_currency', 'NGN')
    currency_symbol = business_context.get('currency_symbol', '₦')

    # Extract amount
    try:
        raw_amount = request_body.get('amount_paid') or request_body.get('amount') or request_body.get('total_amount') or 0
        amount = float(raw_amount)
        if amount <= 0:
            return create_error_response("Receipt amount must be greater than zero", api_path, http_method, action_group)
    except Exception:
        return create_error_response("Invalid amount format", api_path, http_method, action_group)

    # Prepare data for invoice_service (no receipt_number - it will be generated there)
    receipt_data = {
        "business_id": business_id,
        "date": request_body.get('date'),
        "description": request_body.get('description', 'Payment received'),
        "amount": amount,
        "currency_symbol": currency_symbol,
        "currency_code": currency_code,
        "payment_method": request_body.get('payment_method', 'Cash'),
        "customer_name": request_body.get('customer_name'),
        "customer_address": request_body.get('customer_address', ''),
        "customer_email": request_body.get('customer_email'),
        "customer_phone": request_body.get('customer_phone'),
        "line_items": request_body.get('line_items', []),
        "notes": request_body.get('notes', ''),
        "business_name": business_context.get('business_name', 'Unknown Business'),
        "business_phone": business_context.get('business_phone'),
        "business_email": business_context.get('business_email'),
        "business_address": business_context.get('business_address'),
        "logo_url": business_context.get('logo_url'),
        # Add VAT/Discount fields
        "tax_amount": float(request_body.get('tax_amount') or 0),
        "discount_amount": float(request_body.get('discount_amount') or 0),
        "tax_rate": float(request_body.get('tax_rate') or 0),
        "subtotal_amount": float(request_body.get('subtotal_amount') or 0)
    }

    print(f"Sending to invoice_service: {json.dumps(receipt_data, indent=2)}")

    try:
        response = requests.post(
            f"{INVOICE_SERVICE_URL}/generate-receipt",
            json=receipt_data,
            timeout=30
        )

        if response.status_code != 200:
            return create_error_response(f"Receipt service error: {response.text}", api_path, http_method, action_group)

        # Extract document info from response headers
        receipt_number = response.headers.get('X-Document-Number', 'RCP-UNKNOWN')
        receipt_id = response.headers.get('X-Document-Id')
        linked_invoice = response.headers.get('X-Linked-Invoice', '')
        
        print(f"Receipt generated: {receipt_number} (ID: {receipt_id}, Linked: {linked_invoice})")

        # Upload PDF to S3
        s3_url = upload_to_s3(response.content, 'receipts', receipt_number, business_id)

        return create_success_response({
            "message": f"Receipt {receipt_number} generated successfully",
            "document_number": receipt_number,
            "receipt_id": receipt_id,
            "linked_invoice": linked_invoice if linked_invoice else None,
            "download_url": s3_url,
            "status": "completed"
        }, api_path, http_method, action_group)

    except Exception as e:
        print(f"Error generating receipt: {e}")
        import traceback; traceback.print_exc()
        return create_error_response(f"Failed to generate receipt: {str(e)}", api_path, http_method, action_group)

def get_documents(event: Dict[str, Any], api_path: str, http_method: str, action_group: str) -> Dict[str, Any]:
    """
    Query invoices or receipts from the database
    """
    qs = event.get('queryStringParameters') or {}
    
    # Support both new and old schema param names if they differ
    doc_type = qs.get('document_type', 'invoice')
    business_id = qs.get('business_id')
    
    if not business_id:
        return create_error_response("business_id is required", api_path, http_method, action_group)
        
    try:
        if not get_db_session:
            return create_error_response("Database not available", api_path, http_method, action_group)
            
        with get_db_session() as session:
            query = None
            if doc_type == 'invoice' and Invoice:
                query = session.query(Invoice).filter(Invoice.business_id == business_id)
                # Apply filters
                if qs.get('document_number'):
                    query = query.filter(Invoice.invoice_number == qs.get('document_number'))
                if qs.get('start_date'):
                    query = query.filter(Invoice.invoice_date >= datetime.strptime(qs.get('start_date'), '%Y-%m-%d').date())
                if qs.get('end_date'):
                    query = query.filter(Invoice.invoice_date <= datetime.strptime(qs.get('end_date'), '%Y-%m-%d').date())
                
                # Order and limit
                docs = query.order_by(Invoice.invoice_date.desc()).limit(int(qs.get('limit', 10))).all()
                
                results = []
                for d in docs:
                    results.append({
                        "document_id": str(d.invoice_id),
                        "document_number": d.invoice_number,
                        "document_type": "invoice",
                        "date": str(d.invoice_date),
                        "total_amount": float(d.total_amount),
                        "currency_symbol": "₦", # Simplify for now
                        "status": d.status,
                        "download_url": None # We don't store signed URLs permanently
                    })
                    
            elif doc_type == 'receipt' and Receipt:
                query = session.query(Receipt).filter(Receipt.business_id == business_id)
                if qs.get('document_number'):
                    query = query.filter(Receipt.receipt_number == qs.get('document_number'))
                if qs.get('start_date'):
                    query = query.filter(Receipt.receipt_date >= datetime.strptime(qs.get('start_date'), '%Y-%m-%d').date())
                
                docs = query.order_by(Receipt.receipt_date.desc()).limit(int(qs.get('limit', 10))).all()
                
                results = []
                for d in docs:
                    results.append({
                        "document_id": str(d.receipt_id),
                        "document_number": d.receipt_number,
                        "document_type": "receipt",
                        "date": str(d.receipt_date),
                        "total_amount": float(d.total_amount),
                        "currency_symbol": "₦",
                        "payment_method": d.payment_method,
                        "download_url": None
                    })
            else:
                results = []

            return create_success_response({
                "documents": results,
                "total_count": len(results),
                "status": "success"
            }, api_path, http_method, action_group)
            
    except Exception as e:
        print(f"Error querying documents: {e}")
        import traceback; traceback.print_exc()
        return create_error_response(f"Query failed: {str(e)}", api_path, http_method, action_group)

def upload_to_s3(file_content: bytes, document_type: str, document_number: str, business_id: str) -> str:
    """
    Upload PDF to S3 and return a presigned URL.
    """
    bucket = os.environ.get('DOCUMENTS_BUCKET_NAME')
    if not bucket:
        print("DOCUMENTS_BUCKET_NAME env var not set")
        return ""
        
    s3 = boto3.client('s3')
    key = f"{document_type}/{business_id}/{datetime.now().year}/{document_number}.pdf"
    
    try:
        s3.put_object(
            Bucket=bucket,
            Key=key,
            Body=file_content,
            ContentType='application/pdf'
        )
        
        public_url = f"https://{bucket}.s3.amazonaws.com/{key}"
        
        if create_short_url:
            try:
                short_url_resp = create_short_url(document_type, document_number, bucket, key, business_id)
            except Exception as e:
                print(f"Short URL creation failed: {e}, {short_url_resp}")

        return public_url
        
    except Exception as e:
        print(f"S3 upload failed: {e}")
        return ""

def create_success_response(body: Dict[str, Any], api_path: str, http_method: str, action_group: str) -> Dict[str, Any]:
    """
    Standardize success response format for Bedrock Agents.
    Wraps the result in the 'whatsapp' envelope if needed.
    """
    # Create the envelope with "whatsapp" key if applicable
    body_with_wa = _attach_whatsapp_envelope(api_path, body)
    
    return {
        "messageVersion": "1.0",
        "response": {
            "actionGroup": action_group,
            "apiPath": api_path,
            "httpMethod": http_method,
            "httpStatusCode": 200,
            "responseBody": {
                "application/json": {
                    "body": json.dumps(body_with_wa)
                }
            }
        }
    }

def create_error_response(message: str, api_path: str, http_method: str, action_group: str = "DocumentActions") -> Dict[str, Any]:
    """
    Standardize error response format for Bedrock Agents
    """
    return {
        "messageVersion": "1.0",
        "response": {
            "actionGroup": action_group,
            "apiPath": api_path,
            "httpMethod": http_method,
            "httpStatusCode": 400,
            "responseBody": {
                "application/json": {
                    "body": json.dumps({"error": message, "status": "failed"})
                }
            }
        }
    }
    