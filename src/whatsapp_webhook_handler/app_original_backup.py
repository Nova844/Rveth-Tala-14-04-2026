"""
Optimized Twilio Webhook Handler with Built-in Onboarding
Reduces Lambda invocations and database calls by handling user lookup upfront.
"""
import boto3
import os
import re
import base64
from datetime import datetime
from urllib.parse import parse_qs
from rvlib.database import get_db_session
from rvlib.services.user_service import UserService

# Environment variables
AGENT_ID = os.environ.get("BEDROCK_AGENT_ID")
AGENT_ALIAS_ID = os.environ.get("BEDROCK_AGENT_ALIAS_ID").split(",")[0]
AWS_REGION = os.environ.get("AWS_REGION", "eu-west-1")

try:
    bedrock_client = boto3.client('bedrock-agent-runtime', region_name=AWS_REGION)
except Exception as e:
    print(f"Error initializing boto3 client: {e}")
    bedrock_client = None


def determine_onboarding_stage(user, businesses):
    """
    Determines user's onboarding stage.
    
    Returns:
        tuple: (stage_code, stage_description)
    """
    if not user:
        return ("new", "New user - needs account creation")
    
    if not user.first_name:
        return ("needs_name", "User exists but needs name")
    
    if not businesses:
        return ("needs_business", "User has name but no business")
    
    return ("active", "Fully onboarded user")


def build_agent_context(user, stage_code, businesses):
    """
    Builds minimal context string for the agent.
    
    Args:
        user: User object or None
        stage_code: str - one of: new, needs_name, needs_business, active
        businesses: list of Business objects
        
    Returns:
        str: Compact context string
    """
    # Get current date
    current_date = datetime.now().strftime("%Y-%m-%d")
    
    if stage_code == "new":
        return "[NEW_USER|NO_ID|DATE:{current_date}]"
    
    user_id = str(user.user_id)
    first_name = user.first_name or "Unknown"
    biz_count = len(businesses)
    
    # Compact format: [USER_ID|NAME|STAGE|BIZ_COUNT]
    return f"[{user_id}|{first_name}|{stage_code.upper()}|{biz_count}|DATE:{current_date}]"


def build_agent_instructions(stage_code, user_name=None):
    """
    Builds stage-specific instructions for the agent.
    
    Args:
        stage_code: str - onboarding stage
        user_name: str - user's first name (if available)
        
    Returns:
        str: Instructions for the agent
    """
    instructions = {
                "new": """
        NEW USER ONBOARDING:
        This is a brand new user. Greet them warmly and ask for their first name.
        After getting their name, call the update_user_name function.
        """,
                "needs_name": """
        NAME COLLECTION:
        This user exists but hasn't provided their name yet.
        Ask for their first name in a friendly way.
        Once you have it, call the update_user_name function.
        """,
                "needs_business": f"""
        BUSINESS SETUP:
        Welcome back, {user_name or 'there'}! 
        Ask for their business name and optional details (category, address).
        Once you have the business name, call the create_business function.
        """,
                "active": f"""
        ACTIVE USER:
        Welcome back, {user_name or 'there'}!
        This user is fully onboarded. Handle their financial requests normally.
        Available functions: record transactions, create invoices, check balances, etc.
        """
    }
    
    return instructions.get(stage_code, "")

def create_twiml_response_with_media(message, media_url=None):
    """
    Helper function to format a response for Twilio in TwiML format.
    Handles message splitting and optional media attachment.
    """
    message = message.replace('**', '*')  # Convert markdown to WhatsApp formatting
    
    message_parts = message.split("|||")
    twiml_messages = []
    
    for i, part in enumerate(message_parts):
        if not part.strip():
            continue
            
        # Add media only to the first message
        if i == 0 and media_url:
            twiml_messages.append(
                f'<Message><Body>{part.strip()}</Body><Media>{media_url}</Media></Message>'
            )
        else:
            twiml_messages.append(f'<Message>{part.strip()}</Message>')
    
    return f'<Response>{"".join(twiml_messages)}</Response>'

def create_twiml_response(message):
    """
    Helper function to format a response for Twilio in TwiML format.
    Handles message splitting with the ||| delimiter.
    """
    message = message.replace('**', '*')  # Convert markdown to WhatsApp formatting
    
    message_parts = message.split("|||")
    twiml_messages = [f'<Message>{part.strip()}</Message>' 
                      for part in message_parts if part.strip()]
    return f'<Response>{"".join(twiml_messages)}</Response>'


def lambda_handler(event, context):
    """
    Optimized handler that performs user lookup before calling Bedrock.
    
    Flow:
    1. Extract phone number from Twilio webhook
    2. Query database once to get user + businesses
    3. Determine onboarding stage
    4. Build minimal context
    5. Invoke Bedrock agent with context
    6. Return response to Twilio
    """
    if not bedrock_client:
        print("Boto3 client is not initialized.")
        error_response = create_twiml_response(
            "Sorry, the service is currently unavailable."
        )
        return {
            'statusCode': 503,
            'headers': {'Content-Type': 'text/xml'},
            'body': error_response
        }

    try:
        # ============================================================
        # STEP 1: Parse Twilio Request
        # ============================================================
        body_str = event.get('body', '')
        if event.get('isBase64Encoded', False):
            body_str = base64.b64decode(body_str).decode('utf-8')

        parsed_body = parse_qs(body_str)
        incoming_msg = parsed_body.get('Body', [''])[0]
        from_number = parsed_body.get('From', ['default-session-id'])[0]

        # Sanitize phone number for session ID
        session_id = re.sub(r'[^0-9a-zA-Z._:-]', '', from_number)

        if not incoming_msg:
            print("Warning: Empty message received")
            return {
                'statusCode': 400,
                'headers': {'Content-Type': 'text/xml'},
                'body': create_twiml_response("Please send a message.")
            }

        # ============================================================
        # STEP 2: Database Lookup (Single Session)
        # ============================================================
        print(f"Looking up user: {from_number}")
        
        with get_db_session() as db_session:
            user_service = UserService(db_session)
            
            # Get or create user
            user = user_service.get_user_by_phone(from_number)
            if not user:
                print(f"Creating new user: {from_number}")
                user = user_service.create_user(from_number)
            
            # Get businesses if user exists
            businesses = []
            if user and user.first_name:
                businesses = user_service.get_user_businesses(user.user_id)
            
            # Determine stage
            stage_code, stage_desc = determine_onboarding_stage(user, businesses)
            print(f"User stage: {stage_code} - {stage_desc}")
            
            # Build compact context
            context = build_agent_context(user, stage_code, businesses)
            instructions = build_agent_instructions(
                stage_code, 
                user.first_name if user else None
            )

        # ============================================================
        # STEP 3: Build Agent Input
        # ============================================================
        # Prepend context and instructions to user message
        agent_input = f"""CONTEXT: {context}

                    {instructions}

                    USER MESSAGE: {incoming_msg}"""

        print(f"Agent input prepared. Context: {context}")

        # ============================================================
        # STEP 4: Invoke Bedrock Agent
        # ============================================================
        print(f"Invoking Bedrock agent (session: {session_id})")
        
        response = bedrock_client.invoke_agent(
            agentId=AGENT_ID,
            agentAliasId=AGENT_ALIAS_ID,
            sessionId=session_id,
            inputText=agent_input,
        )

        # ============================================================
        # STEP 5: Process Streaming Response
        # ============================================================
        agent_response_text = ""
        event_stream = response.get('completion', [])
        
        for event_chunk in event_stream:
            if 'chunk' in event_chunk:
                data = event_chunk['chunk']['bytes']
                agent_response_text += data.decode('utf-8')

        if not agent_response_text:
            agent_response_text = "I'm sorry, I didn't get a response. Could you try again?"

        # ============================================================
        # STEP 6: Format and Return Response
        # ============================================================
        media_url = None
        # Look for S3 URLs in the response (PDF files or presigned URLs)
        # Match full HTTPS URLs ending in .pdf or containing common S3/document patterns
        url_pattern = r'https://[^\s]+\.pdf(?:\?[^\s]*)?'  # Matches .pdf URLs with optional query params
        urls = re.findall(url_pattern, agent_response_text)
        clean_response = agent_response_text
        if urls:
            # Extract first URL found
            media_url = urls[0]
            print(f"Extracted media URL: {media_url}")
            # Remove the URL from the text message
            clean_response = re.sub(re.escape(media_url), '', agent_response_text).strip()
        
        twiml_response = create_twiml_response_with_media(clean_response, media_url)
        return {
            'statusCode': 200,
            'headers': {'Content-Type': 'text/xml'},
            'body': twiml_response
        }

    except Exception as e:
        print(f"Error during lambda execution: {e}")
        import traceback
        traceback.print_exc()
        
        error_response = create_twiml_response(
            "Sorry, an unexpected error occurred."
        )
        return {
            'statusCode': 500,
            'headers': {'Content-Type': 'text/xml'},
            'body': error_response
        }