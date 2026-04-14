"""
WhatsApp Cloud Webhook Handler with Bedrock Agent Confirmation Support
Handles both normal agent responses and return control for user confirmation.
Sends responses directly via WhatsApp Cloud API.
"""
import boto3
import os
import re
import json

import base64
import urllib.request
import urllib.parse
from datetime import datetime

from rvlib.database import get_db_session
from rvlib.services.user_service import UserService
from rvlib.models.financial import Classification
from rvlib.services.confirmation_session import (
    store_pending_confirmation,
    get_pending_confirmation,
    clear_pending_confirmation,
    is_affirmative
)
from rvlib.helpers.confirmation_messages import build_confirmation_message
from rvlib.services.conversation_logger import ConversationLogger

# Environment variables
AGENT_ID = os.environ.get("BEDROCK_AGENT_ID")
AGENT_ALIAS_ID = os.environ.get("BEDROCK_AGENT_ALIAS_ID").split(",")[0]
AWS_REGION = os.environ.get("AWS_REGION", "eu-west-1")
VERIFY_TOKEN = os.environ.get("WHATSAPP_VERIFY_TOKEN", "default-verify-token")
WHATSAPP_ACCESS_TOKEN = os.environ.get("WHATSAPP_ACCESS_TOKEN")
WHATSAPP_PHONE_NUMBER_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID")

# Initialize Logger
conversation_logger = ConversationLogger()

print(f"RUNTIME CONFIG: AgentID={AGENT_ID}, AliasID={AGENT_ALIAS_ID}, Region={AWS_REGION}")
print(f"RUNTIME CONFIG: DB_SECRET_ARN={os.environ.get('DB_SECRET_ARN')}")

# Initialize Clients
try:
    bedrock_client = boto3.client('bedrock-agent-runtime', region_name=AWS_REGION)
except Exception as e:
    print(f"Error initializing boto3 client: {e}")
    bedrock_client = None



def _send_whatsapp_message(to_number: str, message_body: str, media_url: str | None, 
                          access_token: str, phone_number_id: str) -> dict:
    """
    Sends a message via WhatsApp Cloud API.
    """
    url = f"https://graph.facebook.com/v21.0/{phone_number_id}/messages"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to_number,
    }

    if media_url:
        media_type = "image" # Default
        try:
             # Perform HEAD request to check Content-Type
             req = urllib.request.Request(media_url, method='HEAD')
             with urllib.request.urlopen(req, timeout=5) as resp:
                 content_type = resp.headers.get('Content-Type', '').lower()
                 if 'application/pdf' in content_type:
                     media_type = "document"
                 elif 'image/' in content_type:
                     media_type = "image"
        except Exception as e:
             print(f"Warning: HEAD request failed for {media_url}: {e}. Falling back to extension check.")
             if media_url.lower().endswith('.pdf'):
                 media_type = "document"

        if media_type == "document":
            payload["type"] = "document"
            payload["document"] = {
                "link": media_url,
                "caption": message_body,
                "filename": "document.pdf"
            }
        else:
            payload["type"] = "image"
            payload["image"] = {
                "link": media_url,
                "caption": message_body
            }
    else:
        payload["type"] = "text"
        payload["text"] = {"body": message_body}

    req = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'), headers=headers, method='POST')
    
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            resp_body = resp.read().decode("utf-8")
            return json.loads(resp_body)
    except urllib.error.HTTPError as e:
        error_body = e.read().decode('utf-8')
        print(f"HTTP Error sending to WhatsApp: {e.code} - {error_body}")
        # Don't raise, just return error so we don't crash the webhook
        return {"error": error_body, "status": e.code}
    except Exception as e:
        print(f"Error sending to WhatsApp: {e}")
        return {"error": str(e)}

def _send_whatsapp_action(to_number: str, action: str, access_token: str, phone_number_id: str, message_id: str = None) -> dict:
    """
    Sends a typing indicator and marks as read in WhatsApp Cloud API.
    """
    url = f"https://graph.facebook.com/v21.0/{phone_number_id}/messages"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to_number,
    }

    if action == "typing_on":
        payload["status"] = "read"
        payload["typing_indicator"] = {
              "type": "text"
        }
        if message_id:
            payload["message_id"] = message_id
    else:
        payload["sender_action"] = action

    req = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'), headers=headers, method='POST')
    
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            resp_body = resp.read().decode("utf-8")
            print(f"WhatsApp action '{action}' sent to {to_number}: {resp_body}")
            return json.loads(resp_body)
    except urllib.error.HTTPError as e:
        error_body = e.read().decode('utf-8')
        print(f"Error sending WhatsApp action '{action}': {e.code} - {error_body}")
        return {"error": error_body, "status": e.code}
    except Exception as e:
        print(f"Error sending WhatsApp action '{action}': {e}")
        return {"error": str(e)}

def _get_media_url(media_id: str, access_token: str) -> str | None:
    """
    Fetches the media URL from WhatsApp Cloud API using the media ID.
    """
    url = f"https://graph.facebook.com/v21.0/{media_id}"
    headers = {
        "Authorization": f"Bearer {access_token}"
    }
    
    req = urllib.request.Request(url, headers=headers, method='GET')
    
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            resp_body = resp.read().decode("utf-8")
            data = json.loads(resp_body)
            return data.get("url")
    except Exception as e:
        print(f"Error fetching media URL for {media_id}: {e}")
        return None

def determine_onboarding_stage(user, businesses):
    """
    Determines user's onboarding stage.

    Returns:
        tuple: (stage_code, stage_description)
    """
    if not user:
        return ("new", "New user - needs account creation")

    # Check if user was added as a member to an existing business (has businesses but no name)
    if not user.first_name and businesses:
        return ("invited_member", "User was invited to a business - needs name only")

    if not user.first_name:
        return ("needs_name", "User exists but needs name")

    if not businesses:
        return ("needs_business", "User has name but no business")

    return ("active", "Fully onboarded user")


def build_agent_context(user, stage_code, businesses, classifications=None, media_info=None):
    """
    Builds compact but rich context string for the agent.
    """
    # Get current date
    current_date = datetime.now().strftime("%Y-%m-%d")

    if stage_code == "new":
        return f"[NEW_USER|NO_ID|DATE:{current_date}]"

    user_id = str(user.user_id)
    first_name = user.first_name or "Unknown"
    biz_count = len(businesses or [])

    # --------------------------------------------------
    # PRIMARY BUSINESS (default: first one, or flagged)
    # --------------------------------------------------
    primary_business_id = ""
    primary_currency = "NGN"
    if businesses:
        primary_business = next(
            (b for b in businesses if getattr(b, "is_primary", False)),
            businesses[0]
        )
        primary_business_id = str(primary_business.business_id)
        primary_currency = getattr(primary_business, "primary_currency", "NGN") or "NGN"

    # --------------------------------------------------
    # Classifications
    # --------------------------------------------------
    classifications_str = ""
    if classifications and (classifications.get('expense') or classifications.get('income')):
        expense_cats = ", ".join(classifications.get('expense', []))
        income_cats = ", ".join(classifications.get('income', []))

        if expense_cats and income_cats:
            classifications_str = f"|EXPENSE_CATS:{expense_cats}|INCOME_CATS:{income_cats}"
        elif expense_cats:
            classifications_str = f"|EXPENSE_CATS:{expense_cats}"
        elif income_cats:
            classifications_str = f"|INCOME_CATS:{income_cats}"

    # --------------------------------------------------
    # Media info
    # --------------------------------------------------
    media_str = ""
    if media_info and media_info.get('media_url'):
        media_type = media_info.get('media_type', 'unknown')
        media_url = media_info.get('media_url')
        
        # Determine media category (image, video, audio, document)
        if media_type.startswith('image/'):
            media_category = "image"
        elif media_type.startswith('video/'):
            media_category = "video"
        elif media_type.startswith('audio/'):
            media_category = "audio"
        else:
            media_category = "document"

        media_str = f"|MEDIA:{media_category}|MEDIA_URL:{media_url}"

    # --------------------------------------------------
    # Header line
    # --------------------------------------------------
    header = (
        f"[{user_id}"
        f"|{first_name}"
        f"|{stage_code.upper()}"
        f"|{biz_count}"
        f"|PRIMARY_BIZ_ID:{primary_business_id}"
        f"|CURRENCY:{primary_currency}"
        f"|DATE:{current_date}"
        f"{classifications_str}"
        f"{media_str}]"
    )

    # --------------------------------------------------
    # Business summary line
    # --------------------------------------------------
    businesses_str = ""
    if businesses:
        parts = []
        for idx, b in enumerate(businesses, start=1):
            name = getattr(b, "business_name", None) or getattr(b, "name", "Unknown Business")
            category = getattr(b, "category", None) or "Unknown"
            currency = getattr(b, "primary_currency", None) or "NGN"
            bid = str(b.business_id)

            parts.append(
                f"{idx}:{name} (ID={bid}, CAT={category}, CUR={currency})"
            )

        businesses_str = "BUSINESSES: " + "; ".join(parts)
        return f"{header}\n{businesses_str}"

    return header


def build_agent_instructions(stage_code, user_name=None):
    """
    Builds stage-specific instructions for the agent.
    """
    instructions = {
        "new": """
        STRICT NEW USER ONBOARDING:
        MANDATORY: This is a brand new user. Greet them warmly and ask for their first name. 
        DO NOT proceed to business creation until a name is provided.
        """,
        "needs_name": """
        STRICT NAME COLLECTION:
        MANDATORY: This user exists but hasn't provided their name yet.
        Ask for their first name in a friendly way. 
        CRITICAL: This must be a real valid name, not a nickname. If you suspect a nickname, you MUST challenge it and ask for a real name.
        """,
        "invited_member": """
        INVITED MEMBER ONBOARDING:
        This user was added as a team member to an existing business. They do NOT need to create a business.
        Ask: "Hello! Welcome to the team! What name should I call you?"
        After they provide their name: Call updateUserName, then say:
        "Great to have you on board, [Name]! I'm Tala, your AI assistant. I can help you track sales, generate invoices & receipts, and manage inventory. What would you like to do?"
        SKIP all business creation steps.
        """,
        "needs_business": f"""
        STRICT BUSINESS SETUP:
        MANDATORY: This user needs to register their business.
        Ask: "Lovely to meet you, {user_name}. What’s the name of your business?"
        - MANDATORY CALL: createBusiness(user_id, business_name)
        After Business creation → Ask: "Perfect, [Business Name]. Do you have a logo you’d like to upload now?"
        - If user uploads logo (MEDIA_URL in context): CALL uploadLogo(user_id, media_url, business_id). Then PROCEED to signature step.
        - If user skips logo: PROCEED to signature step.
        Next → Ask: "Great! Now, do you have a signature you'd like to upload? This will appear on your invoices and receipts. Please make sure it's on a white background and cropped to fit nicely."
        - If user uploads signature (MEDIA_URL in context): CALL uploadSignature(user_id, media_url, business_id). Then PROCEED to next step.
        - If user skips signature: PROCEED to next step.
        Next → Ask: "Next, to help me set everything up properly, what is your business location (City and Country)? And briefly, what do you sell or provide?"
        - Infer category_code from description (Retail, Food & Beverage, Services, Fashion, Beauty, Construction, Transportation, Technology, Agriculture, Other)
        - Infer currency from country (e.g., Kenya -> KES). Supports all African currencies (e.g. GHS, ZAR, KES, EGP) and major world currencies. MUST BE 3 DIGIT CURRENCY CODE
        CONFIRMATION → Say: "Amazing. So [Name], let me confirm what I have: Business name: [Name], Category: [Category], Country: [Country], Currency: [Currency]. If everything looks correct, just confirm and I’ll save it."
        AFTER CONFIRMATION (CRITICAL - MUST FOLLOW EXACTLY):
        - Call `updateBusiness(business_id, business_name, location, business_email, category_code, primary_currency)`
        - MUST Say EXACTLY: "All set! 🎉 Your business is ready. ||| I'm Tala, your friendly financial assistant and AI business manager. I can help you: ||| • Track sales & expenses ||| • Generate invoices & receipts ||| • Manage your inventory ||| • Analyze your best products ||| ||| 📦 Want to add your product catalog? Just tell me what you sell! ||| You can organize by: ||| ✓ Categories (Footwear, Electronics, etc.) ||| ✓ Tags (seasonal, bestseller, etc.) ||| ✓ Cost & selling price for profit tracking ||| ||| Example: 'Add Nike Air Max, cost 30k, sell for 50k, Footwear category, 20 in stock' ||| ||| What can I do for you today?"
        - DO NOT deviate from this message. DO NOT shorten it. DO NOT paraphrase it.
        """,
        "active": f"""
        ACTIVE USER - FULLY ONBOARDED:
        SKIP all onboarding steps. This user already has their name and business set up.
        DO NOT ask for name, business name, or any onboarding questions.
        Just greet them briefly and help with their request.
        """
    }

    return instructions.get(stage_code, "")


def clean_agent_response(text: str) -> str:
    """
    Removes internal XML tags and thinking text from agent responses.
    Critical to prevent exposing agent's internal processing to users.
    """
    import re
    
    if not text:
        return text
    
    cleaned = text
    
    # First, extract content from tags that should preserve their content
    extract_patterns = [
        (r'<response>(.*?)</response>', r'\1'),
        (r'<answer>(.*?)</answer>', r'\1'),
        (r'<answer>(.*?)$', r'\1'),
    ]
    
    for pattern, replacement in extract_patterns:
        cleaned = re.sub(pattern, replacement, cleaned, flags=re.DOTALL | re.IGNORECASE)
    
    # Then, remove tags entirely
    remove_patterns = [
        r'<thinking>.*?</thinking>',
        r'<function_calls>.*?</function_calls>',
        r'<invoke>.*?</invoke>',
        r'<scratchpad>.*?</scratchpad>',
    ]
    
    for pattern in remove_patterns:
        cleaned = re.sub(pattern, '', cleaned, flags=re.DOTALL | re.IGNORECASE)
    
    # Remove any remaining standalone XML tags
    cleaned = re.sub(r'</?[a-zA-Z_][a-zA-Z0-9_]*>', '', cleaned)
    
    # Clean up extra whitespace
    cleaned = re.sub(r'\n\s*\n\s*\n', '\n\n', cleaned)
    cleaned = cleaned.strip()
    
    return cleaned

def send_response(to_number, message, media_url=None):
    """
    Sends the message directly via WhatsApp Cloud API.
    """
    try:
        # Get WhatsApp credentials from environment
        access_token = WHATSAPP_ACCESS_TOKEN
        phone_number_id = WHATSAPP_PHONE_NUMBER_ID
        
        if not (access_token and phone_number_id):
            print("Error: WhatsApp configuration missing in environment variables.")
            return

        # Clean XML tags first
        message = clean_agent_response(message or "")
        
        # Split message
        message = message.replace("**", "*")
        parts = [p.strip() for p in message.split("|||") if p and p.strip()]
        
        if not parts:
            parts = [""]

        for idx, part in enumerate(parts):
            use_media = media_url if idx == 0 and media_url else None
            print(f"Sending part {idx+1}/{len(parts)} to {to_number}")
            
            res = _send_whatsapp_message(to_number, part, use_media, access_token, phone_number_id)
            print(f"Send result: {res}")
            
            # Log Outbound (Synchronous)
            conversation_logger.log_outbound(to_number, part, use_media)
            
    except Exception as e:
        print(f"Error sending response: {e}")
        import traceback
        traceback.print_exc()


def handle_return_control(event_chunk, session_id, session_attributes, user_phone):
    """
    Handle returnControl events from Bedrock Agent (confirmation required).
    """
    try:
        return_control = event_chunk['returnControl']
        invocation_id = return_control['invocationId']
        invocation_inputs = return_control['invocationInputs'][0]

        print(f"Return control received: invocation_id={invocation_id}")
        
        # Store invocation details in DynamoDB for later retrieval
        success = store_pending_confirmation(
            session_id,
            invocation_id,
            invocation_inputs,
            session_attributes=session_attributes
        )

        if not success:
            print("ERROR: Failed to store confirmation session")
            send_response(user_phone, "Sorry, I couldn't process your request. Please try again.")
            return

        # Determine input type and build message
        if 'functionInvocationInput' in invocation_inputs:
            func_input = invocation_inputs['functionInvocationInput']
            action_group = func_input.get('actionGroup', 'Unknown')
            function_name = func_input.get('function', 'Unknown')
            parameters = func_input.get('parameters', [])

            confirmation_msg = build_confirmation_message(
                action_group,
                function_name,
                parameters
            )

        elif 'apiInvocationInput' in invocation_inputs:
            api_input = invocation_inputs['apiInvocationInput']
            action_group = api_input.get('actionGroup', 'Unknown')
            api_path = api_input.get('apiPath', 'Unknown')
            
            properties = api_input.get('requestBody', {}).get('content', {}).get('application/json', {}).get('properties')
            
            if properties is None:
                parameters = api_input.get('parameters', []) 
                if isinstance(parameters, list):
                    params_list = parameters
                else:
                    params_list = []
            elif isinstance(properties, dict):
                params_list = [{'name': k, 'value': v, 'type': 'string'} for k, v in properties.items()]
            elif isinstance(properties, list):
                params_list = [{'name': p['name'], 'value': p['value'], 'type': 'string'} for p in properties]
            else:
                params_list = []
            
            confirmation_msg = build_confirmation_message(
                action_group,
                api_path.split('/')[-1],
                params_list
            )

        else:
            print(f"ERROR: Unknown invocation input type: {invocation_inputs.keys()}")
            send_response(user_phone, "Sorry, I couldn't understand the request. Please try again.")
            return
        
        send_response(user_phone, confirmation_msg)
        print(f"<<< LEAVING: handle_return_control (CONFIRMATION) for session {session_id}")

    except Exception as e:
        print(f"Error in handle_return_control: {e}")
        import traceback
        traceback.print_exc()
        send_response(user_phone, "Sorry, an error occurred. Please try again.")


def handle_confirmation_response(user_response, session_id, user_phone, media_info=None, message_id=None):
    """
    Handle user's confirmation response (Yes/No) and send back to Bedrock.
    Optionally includes media information if user sent an image/document with their response.
    """
    print(f">>> ENTERING: handle_confirmation_response for session {session_id}. User input: '{user_response}', Media: {media_info is not None}")
    
    try:
        # Retrieve pending confirmation from DynamoDB
        pending = get_pending_confirmation(session_id)

        if not pending:
            print(f"<<< LEAVING: handle_confirmation_response (NO PENDING) for session {session_id}")
            return None

        invocation_id = pending['invocation_id']
        invocation_inputs = pending['invocation_inputs']
        
        # Restore session attributes
        original_session_attributes = pending.get('session_attributes', {})
        reinvoke_attributes = original_session_attributes.copy() if original_session_attributes else {}
        
        if 'user_session_id' not in reinvoke_attributes:
            reinvoke_attributes['user_session_id'] = session_id
        
        # Add media info to session attributes if user sent media with confirmation
        if media_info and media_info.get('media_url'):
            reinvoke_attributes['media_url'] = media_info['media_url']
            reinvoke_attributes['media_type'] = media_info.get('media_type', 'unknown')
            print(f"Media attached to confirmation: {media_info['media_url']}")

        # Check confirm/deny
        if is_affirmative(user_response):
            confirmation_state = "CONFIRM"
            print(f"User confirmed action: {invocation_id}")
        else:
            confirmation_state = "DENY"
            print(f"User denied action: {invocation_id}")

        # Build return control invocation result
        return_control_result = None

        if 'functionInvocationInput' in invocation_inputs:
            func_input = invocation_inputs['functionInvocationInput']
            return_control_result = {
                'functionResult': {
                    'actionGroup': func_input['actionGroup'],
                    'function': func_input['function'],
                    'confirmationState': confirmation_state,
                    'responseBody': {}  # Empty body for DENY/CONFIRM unless calculated
                }
            }
        elif 'apiInvocationInput' in invocation_inputs:
            api_input = invocation_inputs['apiInvocationInput']
            
            # Extract method with priority
            method = (api_input.get('httpMethod') or 
                     api_input.get('verb') or 
                     api_input.get('method') or 
                     'POST')

            return_control_result = {
                'apiResult': {
                    'actionGroup': api_input['actionGroup'],
                    'apiPath': api_input['apiPath'],
                    'httpMethod': method,
                    'confirmationState': confirmation_state,
                    'responseBody': {} # Explicitly empty response body
                }
            }
            
            print(f"DEBUG: Replying to Bedrock: AG={api_input.get('actionGroup')}, Path={api_input.get('apiPath')}, Method={method}, State={confirmation_state}")

        else:
            print("ERROR: Unknown invocation input type in pending confirmation")
            clear_pending_confirmation(session_id)
            return None

        # Send confirmation back to Bedrock
        print(f"Sending confirmation: {confirmation_state} for {invocation_id} to Bedrock.")

        # Only pass user text if they're denying (to capture corrections like "No, change price to 500")
        # If confirming, send empty string to avoid re-triggering the action
        input_text = user_response if confirmation_state == "DENY" else ""

        # Show typing indicator before invoking agent
        _send_whatsapp_action(user_phone, "typing_on", WHATSAPP_ACCESS_TOKEN, WHATSAPP_PHONE_NUMBER_ID, message_id=message_id)

        response = bedrock_client.invoke_agent(
            agentId=AGENT_ID,
            agentAliasId=AGENT_ALIAS_ID,
            sessionId=session_id,
            sessionState={
                'invocationId': invocation_id,
                'returnControlInvocationResults': [return_control_result],
                'sessionAttributes': reinvoke_attributes
            },
            inputText=input_text  # Empty for CONFIRM, full text for DENY
        )

        # Clear the pending confirmation now that we've invoked successfully
        clear_pending_confirmation(session_id)

        # Process the response
        agent_response_text = ""
        event_stream = response.get('completion', [])
        
        for event_chunk in event_stream:
            if 'returnControl' in event_chunk:
                print("Returning control for CHAINLESS action after confirmation...")
                return handle_return_control(event_chunk, session_id, reinvoke_attributes, user_phone)

            if 'chunk' in event_chunk:
                data = event_chunk['chunk']['bytes']
                agent_response_text += data.decode('utf-8')

        if not agent_response_text:
            agent_response_text = "Action completed." if confirmation_state == "CONFIRM" else "Action cancelled."

        # Clean XML tags from response
        agent_response_text = clean_agent_response(agent_response_text)
        
        # Extract media URLs
        media_url = None
        url_pattern = r'https://[^\s]+\.pdf(?:\?[^\s]*)?'
        urls = re.findall(url_pattern, agent_response_text)

        clean_response = agent_response_text
        if urls:
            media_url = urls[0]
            clean_response = re.sub(re.escape(media_url), '', agent_response_text).strip()

        send_response(user_phone, clean_response, media_url)
        print(f"<<< LEAVING: handle_confirmation_response (FINAL) for session {session_id}")

    except Exception as e:
        print(f"Error in handle_confirmation_response: {e}")
        import traceback
        traceback.print_exc()
        clear_pending_confirmation(session_id)
        send_response(user_phone, "Sorry, an error occurred. Please try again.")


def lambda_handler(event, context):
    """
    Main handler for WhatsApp Cloud Webhook.
    """
    print(f">>> ENTERING: lambda_handler. Event: {json.dumps(event)}")
    
    # ============================================================
    # STEP 0: Verification Request (GET)
    # ============================================================
    method = event.get('httpMethod') or event.get('requestContext', {}).get('http', {}).get('method')
    params = event.get('queryStringParameters') or {}
    
    if method == 'GET' and params:
        mode = params.get('hub.mode')
        token = params.get('hub.verify_token')
        challenge = params.get('hub.challenge')
        
        if mode == 'subscribe' and token == VERIFY_TOKEN:
            print("Webhook verified successfully.")
            return {
                'statusCode': 200,
                'body': challenge
            }
        else:
            print("Webhook verification failed.")
            return {
                'statusCode': 403,
                'body': 'Verification failed'
            }

    if not bedrock_client:
        print("Bedrock client not initialized.")
        return {'statusCode': 503, 'body': 'Service Unavailable'}

    try:
        # Initialize from_number early so it's available in except handler
        from_number = None
        
        # ============================================================
        # STEP 1: Parse WhatsApp Cloud Payload
        # ============================================================
        body_str = event.get('body', '{}')
        if event.get('isBase64Encoded', False):
            body_str = base64.b64decode(body_str).decode('utf-8')
        
        body = json.loads(body_str)
        
        # Check if this is a status update or a message
        entry = body.get('entry', [])
        if not entry:
            return {'statusCode': 200, 'body': 'No entry'}
            
        changes = entry[0].get('changes', [])
        if not changes:
            return {'statusCode': 200, 'body': 'No changes'}
            
        value = changes[0].get('value', {})

        # ============================================================
        # STEP 1.5: Environment Filter (Phone Number ID Check)
        # ============================================================
        incoming_phone_number_id = value.get('metadata', {}).get('phone_number_id')
        if incoming_phone_number_id and WHATSAPP_PHONE_NUMBER_ID:
            if incoming_phone_number_id != WHATSAPP_PHONE_NUMBER_ID:
                print(f"Ignoring webhook for phone_number_id={incoming_phone_number_id}. Expected={WHATSAPP_PHONE_NUMBER_ID}")
                return {'statusCode': 200, 'body': 'Ignored mismatching phone_number_id'}
        
        messages = value.get('messages', [])
        
        if not messages:
            # Likely a status update (sent, delivered, read)
            print("Received status update, ignoring.")
            return {'statusCode': 200, 'body': 'Status update ignored'}
            
        message = messages[0]
        from_number = message.get('from') # This is the user's phone number
        if from_number and from_number.startswith('whatsapp:'):
             from_number = from_number.replace('whatsapp:', '')
        msg_id = message.get('id')
        msg_type = message.get('type')
        
        incoming_msg = ""
        media_id = None
        media_type = None
        
        if msg_type == 'text':
            incoming_msg = message.get('text', {}).get('body', '')
        elif msg_type == 'image':
            media_id = message.get('image', {}).get('id')
            media_type = message.get('image', {}).get('mime_type')
            incoming_msg = message.get('image', {}).get('caption', '') # Optional caption
        elif msg_type == 'document':
            media_id = message.get('document', {}).get('id')
            media_type = message.get('document', {}).get('mime_type')
            incoming_msg = message.get('document', {}).get('caption', '')
        else:
            print(f"Unsupported message type: {msg_type}")
            # We can choose to ignore or send a generic "unsupported" message
            # For now, let's try to process it if there's any text, otherwise ignore
            pass

        # Sanitize phone number for session ID
        session_id = re.sub(r'[^0-9a-zA-Z._:-]', '', from_number)

        print(f"User Input: From='{from_number}', Session='{session_id}', Message='{incoming_msg}', MediaID: {media_id}")

        # Log Inbound
        # We use the raw from_number (e.g. 2547...) as session_id for logging to match inbound
        # But 'session_id' variable is sanitized. Let's use 'from_number' if available, or session_id.
        # Ideally, we should be consistent. The table assumes SessionId is the partition key.
        # Let's use session_id (sanitized phone number) for consistency.
        media_url_for_log = None # We don't have URL yet unless we fetch it, but that's expensive for every log
        # If we fetch it later, maybe update? For now, just log text.

        # Let's just pass None if we don't have URL. Or pass "MEDIA:id" string.
        log_media = f"MEDIA_ID:{media_id}" if media_id else None
        conversation_logger.log_inbound(session_id, incoming_msg, media_url=log_media)

        # ============================================================
        # STEP 2: Check for Pending Confirmation
        # ============================================================
        pending_confirmation = get_pending_confirmation(session_id)
        
        if pending_confirmation:
            print(f"Found pending confirmation for session: {session_id}.")
            
            # Fetch media URL if media was sent with confirmation
            media_info = None
            if media_id:
                try:
                    if WHATSAPP_ACCESS_TOKEN:
                        media_url = _get_media_url(media_id, WHATSAPP_ACCESS_TOKEN)
                        if media_url:
                            media_info = {'media_url': media_url, 'media_type': media_type}
                            print(f"Media sent with confirmation: {media_url}")
                except Exception as e:
                    print(f"Error fetching media URL for confirmation: {e}")
            
            handle_confirmation_response(incoming_msg, session_id, from_number, media_info, message_id=msg_id)
            return {'statusCode': 200, 'body': 'Processed'}

        # ============================================================
        # STEP 3: Database Lookup & Context Build
        # ============================================================
        with get_db_session() as db_session:
            user_service = UserService(db_session)
            user = user_service.get_user_by_phone(from_number)
            if not user:
                user = user_service.create_user(from_number)

            businesses = []
            classifications = None
            if user and user.first_name:
                businesses = user_service.get_user_businesses(user.user_id)
                if businesses:
                    business_ids = [b.business_id for b in businesses]
                    
                    # Fetch Classifications
                    expense_classifications = db_session.query(Classification).filter(
                        Classification.business_id.in_(business_ids),
                        Classification.type == "expense",
                        Classification.is_active == True
                    ).all()
                    income_classifications = db_session.query(Classification).filter(
                        Classification.business_id.in_(business_ids),
                        Classification.type == "income",
                        Classification.is_active == True
                    ).all()
                    
                    classifications = {
                        'expense': [c.name for c in expense_classifications],
                        'income': [c.name for c in income_classifications]
                    }

            stage_code, _ = determine_onboarding_stage(user, businesses)
            
            media_info = None
            if media_id:
                # Fetch Media URL
                try:
                    if WHATSAPP_ACCESS_TOKEN:
                        media_url = _get_media_url(media_id, WHATSAPP_ACCESS_TOKEN)
                        if media_url:
                            media_info = {'media_url': media_url, 'media_type': media_type}
                except Exception as e:
                    print(f"Error fetching media URL: {e}")

            context_str = build_agent_context(user, stage_code, businesses, classifications, media_info)
            instructions = build_agent_instructions(stage_code, user.first_name if user else None)

        # ============================================================
        # STEP 4: Invoke Bedrock Agent
        # ============================================================
    
        agent_input = f"CONTEXT: {context_str}\n\n{instructions}\n\nUSER MESSAGE: {incoming_msg}"
        
        business_ids_str = ','.join([str(b.business_id) for b in businesses]) if businesses else ""
        
        session_attributes = {
            'user_session_id': session_id,
            'business_ids': business_ids_str
        }
        
        if media_id:
            session_attributes['media_id'] = media_id

        print(f"Invoking Agent. Session: {session_id}. Context: {context_str.splitlines()[0]}")

        # Show typing indicator before invoking agent
        _send_whatsapp_action(from_number, "typing_on", WHATSAPP_ACCESS_TOKEN, WHATSAPP_PHONE_NUMBER_ID, message_id=msg_id)

        response = bedrock_client.invoke_agent(
            agentId=AGENT_ID,
            agentAliasId=AGENT_ALIAS_ID,
            sessionId=session_id,
            inputText=agent_input,
            sessionState={'sessionAttributes': session_attributes}
        )

        # ============================================================
        # STEP 5: Process Response
        # ============================================================
        agent_response_text = ""
        event_stream = response.get('completion', [])

        for event_chunk in event_stream:
            if 'returnControl' in event_chunk:
                print("Agent requested confirmation (returnControl).")
                handle_return_control(event_chunk, session_id, session_attributes, from_number)
                return {'statusCode': 200, 'body': 'Processed'}

            if 'chunk' in event_chunk:
                data = event_chunk['chunk']['bytes']
                agent_response_text += data.decode('utf-8')

        if not agent_response_text:
            agent_response_text = "I'm sorry, I didn't get a response. Could you try again?"

        # Clean XML tags from response
        agent_response_text = clean_agent_response(agent_response_text)
        
        final_media_url = None
        url_pattern = r'https://[^\s]+\.pdf(?:\?[^\s]*)?'
        urls = re.findall(url_pattern, agent_response_text)
        
        clean_response = agent_response_text
        if urls:
            final_media_url = urls[0]
            clean_response = re.sub(re.escape(final_media_url), '', agent_response_text).strip()
            
        send_response(from_number, clean_response, final_media_url)
        print(f"<<< LEAVING: lambda_handler (FINAL) for session {session_id}")

        return {
            'statusCode': 200,
            'body': 'Processed'
        }

    except Exception as e:
        error_msg = str(e)
        print(f"Error during lambda execution: {error_msg}")
        import traceback
        traceback.print_exc()
        
        # Send user-friendly message when Bedrock or other services fail
        try:
            if from_number:
                maintenance_msg = (
                    "🛠️ Sorry, I'm under maintenance right now. "
                    "Please try again in a few minutes. "
                    "Thank you for your patience!"
                )
                send_response(from_number, maintenance_msg)
        except Exception as notify_error:
            print(f"Failed to send maintenance message: {notify_error}")
        # Return 200 to prevent WhatsApp from retrying the webhook
        # (returning 500 causes WhatsApp to retry, creating a loop)
        return {
            'statusCode': 200,
            'body': 'Error handled gracefully'
        }
