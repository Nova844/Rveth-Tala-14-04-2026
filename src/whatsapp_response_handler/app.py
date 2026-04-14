"""
WhatsApp Cloud Responder (Lambda-invoked)
- Expects payload from webhook handler: {to, message, media_url}
- Sends WhatsApp messages via WhatsApp Cloud API.
- Formats message replacing '|||' with newlines and attaches media_url.
"""

import os
import json
import time
import base64
import urllib.request
import urllib.parse
import boto3
from typing import Optional, Tuple, List
from botocore.config import Config
from rvlib.services.conversation_logger import ConversationLogger

# ---------- Config ----------
REGION = os.environ.get("AWS_REGION") or "eu-west-1"
WHATSAPP_ACCESS_TOKEN = os.environ.get("WHATSAPP_ACCESS_TOKEN")
WHATSAPP_PHONE_NUMBER_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID")


def _format_message(msg: Optional[str]) -> str:
    """
    Format message:
    1. Replace '|||' with double newlines for paragraph breaks
    2. Convert markdown '**bold**' to WhatsApp '*bold*'
    """
    if not msg:
        return ""
    
    # Replace the delimiter with newlines
    msg = msg.replace("|||", "\n\n")
    
    # Convert bold syntax
    msg = msg.replace("**", "*")
    
    return msg.strip()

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


def lambda_handler(event, _context):
    """
    Lambda entry:
      - Reads {to, message, media_url}
      - Grabs WhatsApp creds from cached secret
      - Formats message; sends via WhatsApp Cloud API
    """
    print(f">>> ENTERING: WhatsApp Responder. Event: {json.dumps(event)}")
    
    try:
        # Get WhatsApp credentials from environment
        access_token = WHATSAPP_ACCESS_TOKEN
        phone_number_id = WHATSAPP_PHONE_NUMBER_ID

        if not (access_token and phone_number_id):
            print(f"<<< LEAVING: WhatsApp Responder (ERROR 500) - Config Missing.")
            return {
                "statusCode": 500,
                "body": json.dumps({"error": "WhatsApp configuration missing in environment variables"})
            }

        # Parse payload
        if "body" in event:
             body = json.loads(event["body"]) if isinstance(event["body"], str) else event["body"]
        else:
             body = event

        to = body.get("to")
        message = body.get("message")
        media_url = body.get("media_url")

        if not to:
            print(f"<<< LEAVING: WhatsApp Responder (ERROR 400) - Missing 'to'.")
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "Missing 'to'"})
            }

        # Ensure 'to' has no '+' or spaces
        to = to.replace('+', '').replace(' ', '').replace('-', '')
        
        # Format the single message
        formatted_message = _format_message(message)
        
        print(f"Payload Processed: To='{to}', Media: {media_url is not None}")
        
        try:
            res = _send_whatsapp_message(to, formatted_message, media_url, access_token, phone_number_id)
            print(f"<<< LEAVING: WhatsApp Responder (SUCCESS 200) - Message Sent.")
            
            # Log Outbound (Async)
            ConversationLogger().log_outbound(to, formatted_message, media_url)
            
            return {
                "statusCode": 200,
                "body": json.dumps({
                    "ok": True,
                    "result": res
                })
            }
        except Exception as e:
            print(f"<<< LEAVING: WhatsApp Responder (ERROR 502) - Send Failed: {e}")
            return {
                "statusCode": 502,
                "body": json.dumps({"error": str(e)})
            }

    except Exception as e:
        print(f"Responder error: {e}")
        import traceback
        traceback.print_exc()
        print(f"<<< LEAVING: WhatsApp Responder (EXCEPTION 500) - Unexpected Error.")
        return {
            "statusCode": 500,
            "body": json.dumps({"error": "Unexpected error"})
        }
