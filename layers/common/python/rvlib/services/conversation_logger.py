
import os
import boto3
import json
import uuid
from datetime import datetime
from typing import Optional, Dict

class ConversationLogger:
    """
    Service to log conversation events (Inbound/Outbound) to DynamoDB.
    """
    
    def __init__(self, table_name: str = None):
        self.table_name = table_name or os.environ.get("CONVERSATION_HISTORY_TABLE")
        self.dynamodb = boto3.resource("dynamodb")
        
        if self.table_name:
            self.table = self.dynamodb.Table(self.table_name)
        else:
            print("WARNING: CONVERSATION_HISTORY_TABLE not set. Logging disabled.")
            self.table = None

    def log_inbound(self, session_id: str, message: str, media_url: Optional[str] = None, metadata: Optional[Dict] = None):
        """
        Log an incoming user message.
        """
        self._log_event(session_id, "INBOUND", message, media_url, metadata)

    def log_outbound(self, session_id: str, message: str, media_url: Optional[str] = None, metadata: Optional[Dict] = None):
        """
        Log an outgoing agent message.
        """
        self._log_event(session_id, "OUTBOUND", message, media_url, metadata)

    def _log_event(self, session_id: str, direction: str, message: str, media_url: Optional[str], metadata: Optional[Dict]):
        if not self.table:
            return

        try:
            timestamp = datetime.utcnow().isoformat() + "Z"
            message_id = str(uuid.uuid4())
            
            item = {
                "SessionId": session_id,
                "Timestamp": timestamp,
                "MessageId": message_id,
                "Direction": direction,
                "Message": message or "", # Ensure not None
                "CreatedAt": timestamp
            }
            
            if media_url:
                item["MediaUrl"] = media_url
                
            if metadata:
                # Convert metadata to json-compatible format if needed, or just store map
                # DynamoDB handles Maps fine, but lets ensure Values are simple
                item["Metadata"] = metadata

            # Add TTL (optional, e.g. 90 days)
            # item["ExpiresAt"] = int(time.time()) + (90 * 24 * 60 * 60)

            self.table.put_item(Item=item)
            print(f"Logged {direction} message for session {session_id}")

        except Exception as e:
            print(f"ERROR: Failed to log conversation event: {e}")
