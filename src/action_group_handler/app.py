"""
Streamlined Action Group Handler
Reduced to only functions the agent truly needs to call.
User lookup is now handled by Twilio handler.
"""
import os
import json
from datetime import datetime
from sqlalchemy import func
from rvlib.database import get_db_session
from rvlib.models import User, Business, BusinessMember
from rvlib.services.business_service import BusinessService
from rvlib.services.business_service import BusinessService
from rvlib.services.user_service import UserService
from rvlib.services.product_service import ProductService
from rvlib.services.logo_handler import (
    download_image_from_url,
    validate_image,
    optimize_logo,
    upload_logo_to_s3,
    delete_logo_from_s3
)

def parse_bedrock_request_body(event):
    """
    Parses the nested 'requestBody' from a Bedrock Agent event.
    """
    body = {}
    try:
        request_body_content = event.get('requestBody', {}).get('content', {})
        json_content = request_body_content.get('application/json', {})
        properties = json_content.get('properties', [])
        
        for prop in properties:
            body[prop['name']] = prop['value']
            
    except Exception as e:
        # In case the format is different (e.g., standard Lambda proxy or direct JSON)
        try:
            body_string = json_content.get('body')
            if body_string:
                body = json.loads(body_string)
        except:
            print(f"Error parsing complex request body: {e}")
            return {}
            
    return body

def update_user_name(event):
    """
    Updates user's name during onboarding.
    
    Expects:
        - phone_number (in parameters)
        - first_name (in request body)
        - last_name (optional, in request body)
    """
    try:
        # Get phone number from parameters
        user_id = event['parameters'][0]['value']
        
        # Parse request body for name data
        request_body = parse_bedrock_request_body(event)
        first_name = request_body.get('first_name')
        last_name = request_body.get('last_name', '')
        
        if not first_name:
            return {
                "error": "first_name is required",
                "status": "failed"
            }
        
        with get_db_session() as session:
            user_service = UserService(session)
            
            # Update the user
            updated_user = user_service.update_user_name(
                user_id, # Use the user_id directly
                first_name, 
                last_name
            )

            # Add a check in case update_user_name raises a ValueError
            if not updated_user:
                return {
                    "error": "User not found for the given ID",
                    "status": "failed"
                }
            
            return {
                "message": f"Great, {first_name}! Now, what's the name of your business?",
                "user_id": str(updated_user.user_id),
                "status": updated_user.status,
                "next_step": "needs_business_name"
            }
            
    except Exception as e:
        print(f"Error in update_user_name: {e}")
        import traceback
        traceback.print_exc()
        return {
            "error": f"Failed to update user name: {str(e)}",
            "status": "failed"
        }

def get_user_profile(event):
    """
    Gets user profile information.

    Expects:
        - user_id (in parameters)

    Returns:
        - user_id, first_name, last_name, phone_number, status, business_count
    """
    try:
        # Get user_id from parameters
        user_id = event['parameters'][0]['value']

        if not user_id:
            return {
                "error": "user_id is required",
                "status": "failed"
            }

        with get_db_session() as session:
            from rvlib.models import BusinessMember

            user_service = UserService(session)

            # Get user by ID
            user = session.query(User).filter(User.user_id == user_id).first()

            if not user:
                return {
                    "error": "User not found",
                    "status": "failed"
                }

            # Count businesses
            business_count = session.query(BusinessMember).filter(
                BusinessMember.user_id == user_id
            ).count()

            # Format name
            full_name = f"{user.first_name or ''} {user.last_name or ''}".strip()
            if not full_name:
                full_name = "Not set"

            return {
                "user_id": str(user.user_id),
                "first_name": user.first_name or "",
                "last_name": user.last_name or "",
                "phone_number": user.phone_number,
                "status": user.status,
                "business_count": business_count,
                "message": f"Your profile: {full_name}, {user.phone_number}, {business_count} business(es)",
                "status": "success"
            }

    except Exception as e:
        print(f"Error in get_user_profile: {e}")
        import traceback
        traceback.print_exc()
        return {
            "error": f"Failed to get user profile: {str(e)}",
            "status": "failed"
        }

def create_business(event):
    """
    Creates a business for the user.
    
    Expects in request body:
        - owner_id: str
        - business_name: str
        
        - category_code: str (optional)
        - currency: str (optional, default: NGN)
    """
    try:
        request_body = parse_bedrock_request_body(event)
        
        # Get required fields
        user_id = request_body.get('owner_id')
        business_name = request_body.get('business_name')
        business_email = request_body.get('business_email')
        business_phone = event.get("sessionAttributes", {}).get("user_session_id", "").replace("whatsapp:", "") or event.get("sessionId", "").replace("whatsapp:", "")
        primary_currency = request_body.get('primary_currency', 'NGN')
        category_code = request_body.get('category_code')

        # Fallback: check parameters for user id
        if not user_id:
            try:
                user_id = next(
                    p['value'] for p in event.get('parameters', []) 
                    if p['name'] == 'user_id'
                )
            except StopIteration:
                pass
        
        if not user_id or not business_name:
            return {
                "error": "owner_id and business_name are required",
                "status": "failed"
            }
        
        with get_db_session() as session:
            user_service = UserService(session)
            
             # Check for duplicate business name before calling create_business
            existing = session.query(Business).join(BusinessMember).filter(
                BusinessMember.user_id == user_id,
                Business.business_name == business_name
            ).first()

            if existing:
                 return {
                    "error": "A business with this name already exists for you.",
                    "business_id": str(existing.business_id),
                    "status": "failed"
                }

            new_business = user_service.create_business(
                user_id=user_id,
                business_name=business_name,
                business_phone=business_phone,
                business_email=business_email,
                category=category_code,
                primary_currency=primary_currency
            )
            
            return {
                "message": (
                    f"Excellent! '{new_business.business_name}' has been created. "
                    f"Your business code is {new_business.business_code}. "
                    f"You can now start recording sales, expenses, and generating invoices!"
                ),
                "business_id": str(new_business.business_id),
                "business_code": new_business.business_code,
                "business_name": new_business.business_name,
                "business_phone": new_business.business_phone,
                "business_email": new_business.business_email,
                "status": "onboarding_complete"
            }
            
    except Exception as e:
        print(f"Error in create_business: {e}")
        import traceback
        traceback.print_exc()
        return {
            "error": f"Failed to create business: {str(e)}",
            "status": "failed"
        }

def get_business_categories(event):
    """
    Returns available business categories.
    No parameters required.
    """
    try:
        # Static list of categories since we removed the table
        categories = [
            {"category_name": "Retail", "category_code": "Retail"},
            {"category_name": "Food & Beverage", "category_code": "Food & Beverage"},
            {"category_name": "Services", "category_code": "Services"},
            {"category_name": "Fashion", "category_code": "Fashion"},
            {"category_name": "Beauty", "category_code": "Beauty"},
            {"category_name": "Construction", "category_code": "Construction"},
            {"category_name": "Transportation", "category_code": "Transportation"},
            {"category_name": "Technology", "category_code": "Technology"},
            {"category_name": "Agriculture", "category_code": "Agriculture"},
            {"category_name": "Other", "category_code": "Other"},
        ]
        
        return {
            "categories": categories,
            "message": "Please choose a category for your business from the list above, or skip this step."
        }
            
    except Exception as e:
        print(f"Error in get_business_categories: {e}")
        return {
            "error": f"Failed to fetch categories: {str(e)}",
            "categories": []
        }

def update_business(event):
    """
    Updates business details.

    Expects:
        - business_id (in parameters)

    Optional in request body:
        - business_name: str
        - category_code: str
        - primary_currency: str
        - location: str (NEW)
        - logo_url: str (NEW - URL for display, not S3 key)
    """
    try:
        # Get business_id from parameters
        business_id = next(p['value'] for p in event.get('parameters', []) if p['name'] == 'business_id')

        if not business_id:
            return {
                "error": "business_id is required",
                "status": "failed"
            }

        # Parse request body for fields to update
        request_body = parse_bedrock_request_body(event)
        business_name = request_body.get('business_name')
        business_phone = request_body.get('business_phone')
        business_email = request_body.get('business_email')
        category_code = request_body.get('category_code')
        primary_currency = request_body.get('primary_currency')
        location = request_body.get('location')
        logo_url = request_body.get('logo_url')

        # At least one field must be provided
        if not any([business_name, business_phone, business_email, category_code, primary_currency, location, logo_url]):
            return {
                "error": "At least one field must be provided to update",
                "status": "failed"
            }

        with get_db_session() as session:
            from rvlib.models import SupportedCurrency

            # Get business
            business = session.query(Business).filter(
                Business.business_id == business_id
            ).first()

            if not business:
                return {
                    "error": "Business not found",
                    "status": "failed"
                }

            # Track what was updated
            updates = []
            
            # Helper to update fields
            def safe_update(field_name, new_value, display_name):
                if new_value is not None:
                    old_value = getattr(business, field_name)
                    setattr(business, field_name, new_value)
                    if old_value != new_value:
                        updates.append(f"{display_name} to '{new_value}'")

            safe_update('business_name', business_name, 'name')
            safe_update('location', location, 'location')
            safe_update('logo_url', logo_url, 'logo URL')
            safe_update('business_phone', business_phone, 'phone')
            safe_update('business_email', business_email, 'email')
            safe_update('category', category_code, 'category') # Using category_code var but mapping to category field

            # Update primary currency
            if primary_currency and business.primary_currency != primary_currency:
                currency = session.query(SupportedCurrency).filter(
                    SupportedCurrency.currency_code == primary_currency
                ).first()
                
                if not currency:
                    return {
                        "error": f"Invalid currency code: {primary_currency}",
                        "status": "failed"
                    }

                business.primary_currency = primary_currency
                updates.append(f"currency to '{primary_currency}'")


            session.commit()

            # Build success message
            update_summary = ", ".join(updates)
            message = f"✅ Updated business {business.business_name}: {update_summary}" if updates else f"No changes applied to {business.business_name}."


            return {
                "message": message,
                "business_id": str(business.business_id),
                "business_name": business.business_name,
                "category": business.category or "Uncategorized",
                "primary_currency": business.primary_currency,
                "location": business.location,
                "logo_url": business.logo_url,
                "status": "success"
            }

    except Exception as e:
        print(f"Error in update_business: {e}")
        import traceback
        traceback.print_exc()
        return {
            "error": f"Failed to update business: {str(e)}",
            "status": "failed"
        }
        
def get_user_businesses(event):
    """
    Gets all businesses for a user.

    Expects:
        - user_id (in parameters)
    """
    try:
        user_id = event['parameters'][0]['value']

        with get_db_session() as session:
            user_service = UserService(session)

            businesses = user_service.get_user_businesses(user_id)
            
            if not businesses:
                return {
                    "message": "You don't have any businesses yet. Would you like to create one?",
                    "businesses": []
                }
            
            return {
                "businesses": [
                    {
                        "business_id": str(b.business_id),
                        "business_name": b.business_name,
                        "business_code": b.business_code,
                        "category": b.category or "Uncategorized",
                        "created_at": b.created_at.isoformat()
                    } 
                    for b in businesses
                ]
            }
            
    except Exception as e:
        print(f"Error in get_user_businesses: {e}")
        import traceback
        traceback.print_exc()
        return {
            "error": f"Failed to get businesses: {str(e)}",
            "businesses": []
        }

def get_next_invoice_number(event):
    """
    DEPRECATED: Use get_next_document_number instead
    Gets the next invoice number for a user's business.
    
    Expects in parameters:
        - user_id: str (from context)
    
    Optional in parameters:
        - business_id: str (if user has multiple businesses)
    """
    try:
        # Get user_id from parameters
        user_id = event['parameters'][0]['value']
        
        # Check if business_id was explicitly provided
        business_id = None
        if len(event.get('parameters', [])) > 1:
            business_id = event['parameters'][1]['value']
        
        with get_db_session() as session:
            
            user_service = UserService(session)
            business_service = BusinessService(session)
            
            # If no business_id provided, get user's businesses
            if not business_id:
                businesses = user_service.get_user_businesses(user_id)
                
                if not businesses:
                    return {
                        "error": "You don't have any businesses set up yet.",
                        "status": "failed"
                    }
                
                if len(businesses) > 1:
                    # User has multiple businesses - need to ask which one
                    return {
                        "error": "multiple_businesses",
                        "businesses": [
                            {
                                "business_id": str(b.business_id),
                                "business_name": b.business_name,
                                "business_code": b.business_code
                            }
                            for b in businesses
                        ],
                        "message": "You have multiple businesses. Which one is this invoice for?",
                        "status": "needs_clarification"
                    }
                
                # Use the only business they have
                business_id = businesses[0].business_id
            
            invoice_number = business_service.get_next_invoice_number(business_id)
            
            return {
                "invoice_number": invoice_number,
                "business_id": str(business_id),
                "message": f"Next invoice number is {invoice_number}",
                "status": "success"
            }
            
    except Exception as e:
        print(f"Error in get_next_invoice_number: {e}")
        import traceback
        traceback.print_exc()
        return {
            "error": f"Failed to get invoice number: {str(e)}",
            "status": "failed"
        }

def set_invoice_start_number(event):
    """
    Sets the starting invoice number for a business.
    Use this for onboarding existing businesses.
    
    Expects in request body:
        - business_id: str
        - start_from: int
    """
    try:
        request_body = parse_bedrock_request_body(event)
        business_id = request_body.get('business_id')
        start_from = int(request_body.get('start_from', 1))
        
        with get_db_session() as session:
            
            business_service = BusinessService(session)
            
            business_service.reset_invoice_number(business_id, start_from)
            
            return {
                "message": f"Invoice numbering will start from {start_from}",
                "status": "success"
            }
            
    except Exception as e:
        print(f"Error in set_invoice_start_number: {e}")
        import traceback
        traceback.print_exc()
        return {
            "error": f"Failed to set invoice number: {str(e)}",
            "status": "failed"
        }

def get_next_document_number(event):
    """
    Gets the next document number (invoice or receipt) for a user's business.

    Expects in parameters:
        - document_type: str ('invoice' or 'receipt')
        - user_id: str (from context)

    Optional in parameters:
        - business_id: str (if user has multiple businesses)
    """
    try:
        # Get document_type and user_id from parameters
        document_type = event['parameters'][0]['value']
        user_id = event['parameters'][1]['value']

        # Check if business_id was explicitly provided
        business_id = None
        if len(event.get('parameters', [])) > 2:
            business_id = event['parameters'][2]['value']

        with get_db_session() as session:

            user_service = UserService(session)
            business_service = BusinessService(session)

            # If no business_id provided, get user's businesses
            if not business_id:
                businesses = user_service.get_user_businesses(user_id)

                if not businesses:
                    return {
                        "error": "You don't have any businesses set up yet.",
                        "status": "failed"
                    }

                if len(businesses) > 1:
                    # User has multiple businesses - need to ask which one
                    return {
                        "error": "multiple_businesses",
                        "businesses": [
                            {
                                "business_id": str(b.business_id),
                                "business_name": b.business_name,
                                "business_code": b.business_code
                            }
                            for b in businesses
                        ],
                        "message": f"You have multiple businesses. Which one is this {document_type} for?",
                        "status": "needs_clarification"
                    }

                # Use the only business they have
                business_id = businesses[0].business_id

            # Get appropriate number based on document type
            if document_type == 'invoice':
                document_number = business_service.get_next_invoice_number(business_id)
            elif document_type == 'receipt':
                document_number = business_service.get_next_receipt_number(business_id)
            else:
                return {
                    "error": f"Invalid document type: {document_type}. Must be 'invoice' or 'receipt'.",
                    "status": "failed"
                }

            return {
                "document_number": document_number,
                "document_type": document_type,
                "business_id": str(business_id),
                "message": f"Next {document_type} number is {document_number}",
                "status": "success"
            }

    except Exception as e:
        print(f"Error in get_next_document_number: {e}")
        import traceback
        traceback.print_exc()
        return {
            "error": f"Failed to get document number: {str(e)}",
            "status": "failed"
        }

def get_next_receipt_number(event):
    """
    DEPRECATED: Use get_next_document_number instead
    Gets the next receipt number for a user's business.

    Expects in parameters:
        - user_id: str (from context)

    Optional in parameters:
        - business_id: str (if user has multiple businesses)
    """
    try:
        # Get user_id from parameters
        user_id = event['parameters'][0]['value']

        # Check if business_id was explicitly provided
        business_id = None
        if len(event.get('parameters', [])) > 1:
            business_id = event['parameters'][1]['value']

        with get_db_session() as session:

            user_service = UserService(session)
            business_service = BusinessService(session)

            # If no business_id provided, get user's businesses
            if not business_id:
                businesses = user_service.get_user_businesses(user_id)

                if not businesses:
                    return {
                        "error": "You don't have any businesses set up yet.",
                        "status": "failed"
                    }

                if len(businesses) > 1:
                    # User has multiple businesses - need to ask which one
                    return {
                        "error": "multiple_businesses",
                        "businesses": [
                            {
                                "business_id": str(b.business_id),
                                "business_name": b.business_name,
                                "business_code": b.business_code
                            }
                            for b in businesses
                        ],
                        "message": "You have multiple businesses. Which one is this receipt for?",
                        "status": "needs_clarification"
                    }

                # Use the only business they have
                business_id = businesses[0].business_id

            receipt_number = business_service.get_next_receipt_number(business_id)

            return {
                "receipt_number": receipt_number,
                "business_id": str(business_id),
                "message": f"Next receipt number is {receipt_number}",
                "status": "success"
            }

    except Exception as e:
        print(f"Error in get_next_receipt_number: {e}")
        import traceback
        traceback.print_exc()
        return {
            "error": f"Failed to get receipt number: {str(e)}",
            "status": "failed"
        }

def get_classifications(event):
    """
    Gets all active classifications for a business, grouped by type.

    Expects in request body:
        - user_id: str
        - business_id: str (optional)
        - transaction_type: str (optional - 'expense', 'income', or 'all')

    Returns list of classifications with their names and types.
    """
    try:
        from rvlib.models import Classification, BusinessMember

        request_body = parse_bedrock_request_body(event)
        user_id = request_body.get('user_id')
        business_id = request_body.get('business_id')
        transaction_type = request_body.get('transaction_type', 'all')

        if not user_id:
            return {"error": "user_id is required", "status": "failed"}

        with get_db_session() as session:
            # Auto-detect business if not provided
            if not business_id:
                businesses = session.query(Business).join(BusinessMember).filter(
                    BusinessMember.user_id == user_id,
                    BusinessMember.role.in_(['owner', 'admin']),
                    Business.is_active == True
                ).all()

                if len(businesses) == 0:
                    return {"error": "No business found for user", "status": "failed"}
                elif len(businesses) > 1:
                    return {
                        "error": "Multiple businesses found. Please specify business_id",
                        "businesses": [
                            {
                                "business_id": str(b.business_id),
                                "business_name": b.business_name,
                                "business_code": b.business_code
                            } for b in businesses
                        ],
                        "status": "needs_clarification"
                    }
                business_id = businesses[0].business_id

            # Build query based on transaction_type
            query = session.query(Classification).filter(
                Classification.business_id == business_id,
                Classification.is_active == True
            )

            if transaction_type == 'expense':
                query = query.filter(Classification.type == 'Expense')
            elif transaction_type == 'income':
                query = query.filter(Classification.type == 'Income')
            # 'all' means no filter

            classifications = query.order_by(Classification.type, Classification.name).all()

            # Group by type
            expense_classifications = [
                {"name": c.name, "classification_id": str(c.classification_id)}
                for c in classifications if c.type == 'Expense'
            ]

            income_classifications = [
                {"name": c.name, "classification_id": str(c.classification_id)}
                for c in classifications if c.type == 'Income'
            ]

            return {
                "expense_categories": expense_classifications,
                "income_categories": income_classifications,
                "total_count": len(classifications),
                "message": f"Found {len(expense_classifications)} expense and {len(income_classifications)} income categories",
                "status": "success"
            }

    except Exception as e:
        print(f"Error in get_classifications: {e}")
        import traceback
        traceback.print_exc()
        return {"error": str(e), "status": "failed"}

def record_transaction(event):
    """
    Records a manual transaction (expense or income).

    Expects in request body:
        - user_id: str
        - business_id: str (optional)
        - transaction_date: str (YYYY-MM-DD)
        - description: str
        - amount: float
        - classification_name: str
        - transaction_type: str ('expense' or 'income')
        - notes: str (optional)
    """
    try:
        from datetime import datetime
        from decimal import Decimal
        from rvlib.models import Classification, Transaction, BusinessMember

        request_body = parse_bedrock_request_body(event)

        user_id = request_body.get('user_id')
        business_id = request_body.get('business_id')
        transaction_date = request_body.get('transaction_date')
        description = request_body.get('description')
        amount = float(request_body.get('amount', 0))
        classification_name = request_body.get('classification_name')
        transaction_type = request_body.get('transaction_type')  # 'expense' or 'income'
        notes = request_body.get('notes', '')
        product_name = request_body.get('product_name')
        product_price = request_body.get('product_price')
        quantity = int(request_body.get('quantity', 1))

        # Validation
        if not user_id:
            return {"error": "user_id is required", "status": "failed"}

        if not description:
            return {"error": "description is required", "status": "failed"}

        if amount <= 0:
            return {"error": "Amount must be positive", "status": "failed"}

        if transaction_type not in ['expense', 'income']:
            return {"error": "transaction_type must be 'expense' or 'income'", "status": "failed"}

        if not classification_name:
            return {"error": "classification_name is required", "status": "failed"}

        with get_db_session() as session:
            # Auto-detect business if not provided
            if not business_id:
                businesses = session.query(Business).join(BusinessMember).filter(
                    BusinessMember.user_id == user_id
                ).all()

                if len(businesses) == 0:
                    return {"error": "No business found for user", "status": "failed"}
                elif len(businesses) == 1:
                    business_id = businesses[0].business_id
                else:
                    return {
                        "status": "needs_clarification",
                        "message": "You have multiple businesses. Which one is this transaction for?",
                        "businesses": [
                            {
                                "business_id": str(b.business_id),
                                "business_name": b.business_name,
                                "business_code": b.business_code
                            } for b in businesses
                        ]
                    }

            # Get or create classification
            classification_type = 'Expense' if transaction_type == 'expense' else 'Income'

            # First try exact case-insensitive match
            classification = session.query(Classification).filter(
                Classification.business_id == business_id,
                func.lower(Classification.name) == classification_name.lower(),
                Classification.type == classification_type
            ).first()

            if not classification:
                # Auto-create classification with the exact name provided by agent
                # Agent is responsible for checking existing categories from context
                classification = Classification(
                    business_id=business_id,
                    name=classification_name,  # Use exact name from agent (already capitalized properly)
                    type=classification_type,
                    is_active=True
                )
                session.add(classification)
                session.flush()

            # Get business for currency
            business = session.query(Business).filter(
                Business.business_id == business_id
            ).first()

            if not business:
                return {"error": "Business not found", "status": "failed"}

            # Handle Product Linkage (if name mentioned)
            product_id = None
            product_code = None
            # If agent extracted a product name from description or explicit param
            # For now, let's assume description might contain it or we parse it? 
            # Better: add 'product_name' to input schema. 
            # But we can also check if we have a parameter 'product_name'
            
            
            if product_name:
                from rvlib.services.product_service import ProductService
                product_service = ProductService(session)
                product = product_service.get_or_create_product(
                    business_id=str(business_id),
                    name=product_name,
                    unit_price=product_price if product_price else 0.0 # Default to 0, user can update later or inference might have price?
                )
                product_id = product.product_id
                product_code = product.product_code

            # Create transaction
            # Expenses: Debit (increases expense account)
            # Income: Credit (increases income account)
            txn_type = 'debit' if transaction_type == 'expense' else 'credit'

            transaction = Transaction(
                business_id=business_id,
                classification_id=classification.classification_id,
                transaction_date=datetime.strptime(transaction_date, '%Y-%m-%d').date(),
                description=description,
                amount=Decimal(str(amount)),
                currency_code=business.primary_currency,
                type=txn_type,
                source_document_type='manual',
                source_document_id=None,
                product_id=product_id,
                status='cleared'
            )

            session.add(transaction)
            
            # Deduct stock for income transactions linked to a product
            if transaction_type == 'income' and product_id and quantity > 0:
                try:
                    product_service.deduct_stock(product_id, quantity)
                except Exception as e:
                    print(f"Warning: Failed to deduct stock: {e}")

            session.commit()

            # Format currency amount
            currency_symbol = '₦' if business.primary_currency == 'NGN' else business.primary_currency
            
            msg = f"✅ Recorded {currency_symbol}{amount:,.2f} {transaction_type} for {classification_name}"
            if product_code:
                msg += f" (Product: {product_name} - {product_code})"

            return {
                "message": msg,
                "transaction_id": str(transaction.transaction_id),
                "amount": float(amount),
                "classification": classification_name,
                "type": transaction_type,
                "product_id": str(product_id) if product_id else None,
                "product_code": product_code,
                "status": "success"
            }

    except ValueError as e:
        # Date parsing error or invalid decimal
        print(f"Validation error in record_transaction: {e}")
        return {
            "error": f"Invalid data: {str(e)}",
            "status": "failed"
        }
    except Exception as e:
        print(f"Error in record_transaction: {e}")
        import traceback
        traceback.print_exc()
        return {
            "error": f"Failed to record transaction: {str(e)}",
            "status": "failed"
        }

def get_transactions(event):
    """
    Query transactions with optional filters.

    Expects in parameters:
        - user_id: str (required)
        - business_id: str (optional)
        - transaction_type: str (optional: 'expense', 'income', 'all')
        - start_date: str (optional, YYYY-MM-DD)
        - end_date: str (optional, YYYY-MM-DD)
        - limit: int (optional, default 20)

    Returns:
        - transactions: list of transaction objects
        - total_count: int
        - total_expenses: float
        - total_income: float
        - message: summary string for user
    """
    try:
        from datetime import datetime
        from decimal import Decimal
        from rvlib.models import Classification, Transaction, BusinessMember, Product, Invoice, Receipt

        # Parse parameters from query string
        parameters = event.get('parameters', [])
        params = {p['name']: p['value'] for p in parameters}

        user_id = params.get('user_id')
        business_id = params.get('business_id')
        transaction_type = params.get('transaction_type', 'all')  # 'expense', 'income', or 'all'
        start_date = params.get('start_date')
        end_date = params.get('end_date')
        limit = int(params.get('limit', 20))

        # Validation
        if not user_id:
            return {"error": "user_id is required", "status": "failed"}

        if transaction_type not in ['expense', 'income', 'all']:
            return {"error": "transaction_type must be 'expense', 'income', or 'all'", "status": "failed"}

        with get_db_session() as session:
            # Auto-detect business if not provided
            if not business_id:
                businesses = session.query(Business).join(BusinessMember).filter(
                    BusinessMember.user_id == user_id
                ).all()

                if len(businesses) == 0:
                    return {"error": "No business found for user", "status": "failed"}
                elif len(businesses) == 1:
                    business_id = businesses[0].business_id
                else:
                    return {
                        "status": "needs_clarification",
                        "message": "You have multiple businesses. Which one do you want to see transactions for?",
                        "businesses": [
                            {
                                "business_id": str(b.business_id),
                                "business_name": b.business_name,
                                "business_code": b.business_code
                            } for b in businesses
                        ]
                    }

            # Build query
            query = session.query(Transaction, Classification, Product).join(
                Classification,
                Transaction.classification_id == Classification.classification_id
            ).outerjoin(
                Product,
                Transaction.product_id == Product.product_id
            ).filter(
                Transaction.business_id == business_id
            )

            # Filter by transaction type
            if transaction_type == 'expense':
                query = query.filter(Transaction.type == 'debit')
            elif transaction_type == 'income':
                query = query.filter(Transaction.type == 'credit')

            # Filter by date range
            if start_date:
                start = datetime.strptime(start_date, '%Y-%m-%d').date()
                query = query.filter(Transaction.transaction_date >= start)

            if end_date:
                end = datetime.strptime(end_date, '%Y-%m-%d').date()
                query = query.filter(Transaction.transaction_date <= end)

            # Order by date descending (most recent first)
            query = query.order_by(Transaction.transaction_date.desc())

            # Get all matching transactions for totals calculation
            all_results = query.all()

            # Apply limit for display
            results = all_results[:limit]

            # Calculate totals
            total_expenses = sum(
                float(t.amount) for t, c, p in all_results if t.type == 'debit'
            )
            total_income = sum(
                float(t.amount) for t, c, p in all_results if t.type == 'credit'
            )

            # Get business for currency
            business = session.query(Business).filter(
                Business.business_id == business_id
            ).first()

            currency_symbol = '₦' if business.primary_currency == 'NGN' else business.primary_currency

            # Format transactions with product hydration
            transactions = []
            for txn, classification, product in results:
                txn_dict = {
                    "transaction_id": str(txn.transaction_id),
                    "date": txn.transaction_date.strftime('%Y-%m-%d'),
                    "description": txn.description,
                    "amount": float(txn.amount),
                    "category": classification.name,
                    "type": "expense" if txn.type == 'debit' else "income",
                    "status": txn.status,
                    "products": []
                }
                
                # Fallback: If product linkage exists but outerjoin didn't return it
                if not product and txn.product_id:
                    product = session.query(Product).filter(Product.product_id == txn.product_id).first()

                # Case 1: Manual Transaction Linked to Product
                if product:
                    txn_dict['products'].append({
                        "name": product.name,
                        "code": product.product_code,
                        "quantity": 1, # Default for manual
                        "amount": float(txn.amount) 
                    })
                
                # Case 2: Source Document (Invoice/Receipt) - Hydrate Line Items
                elif txn.source_document_type == 'invoice' and txn.source_document_id:
                    inv = session.query(Invoice).filter(Invoice.invoice_id == txn.source_document_id).first()
                    if inv and inv.line_items:
                        for item in inv.line_items:
                            # Robust extraction: check name, description, item, or fallback
                            p_name = item.get('name') or item.get('description') or item.get('item') or 'Unknown'
                            txn_dict['products'].append({
                                "name": p_name,
                                "code": item.get('sku', ''),
                                "quantity": item.get('quantity', 1),
                                "amount": item.get('amount', 0)
                            })
                            
                elif txn.source_document_type == 'receipt' and txn.source_document_id:
                    rcp = session.query(Receipt).filter(Receipt.receipt_id == txn.source_document_id).first()
                    if rcp and rcp.line_items:
                        for item in rcp.line_items:
                            # Robust extraction
                            p_name = item.get('name') or item.get('description') or item.get('item') or 'Unknown'
                            txn_dict['products'].append({
                                "name": p_name,
                                "code": item.get('sku', ''),
                                "quantity": item.get('quantity', 1),
                                "amount": item.get('amount', 0)
                            })

                transactions.append(txn_dict)

            # Build summary message
            if transaction_type == 'expense':
                message = f"Found {len(all_results)} expenses totaling {currency_symbol}{total_expenses:,.2f}"
            elif transaction_type == 'income':
                message = f"Found {len(all_results)} income transactions totaling {currency_symbol}{total_income:,.2f}"
            else:
                message = f"Found {len(all_results)} transactions: {currency_symbol}{total_income:,.2f} income, {currency_symbol}{total_expenses:,.2f} expenses"

            if len(all_results) > limit:
                message += f" (showing first {limit})"

            return {
                "transactions": transactions,
                "total_count": len(all_results),
                "total_expenses": total_expenses,
                "total_income": total_income,
                "currency": business.primary_currency,
                "currency_symbol": currency_symbol,
                "message": message,
                "status": "success"
            }

    except ValueError as e:
        # Date parsing error
        print(f"Validation error in get_transactions: {e}")
        return {
            "error": f"Invalid data: {str(e)}",
            "status": "failed"
        }
    except Exception as e:
        print(f"Error in get_transactions: {e}")
        import traceback
        traceback.print_exc()
        return {
            "error": f"Failed to get transactions: {str(e)}",
            "status": "failed"
        }

def upload_logo(event):
    """
    Upload business logo from WhatsApp image.

    Workflow:
    1. Download image from WhatsApp Cloud API media URL
    2. Validate format (PNG only) and size (<5MB)
    3. Check for existing logo → Return confirmation request if exists
    4. Optimize image (resize to 300x100px max, compress)
    5. Upload to S3 at logos/{business_id}.png
    6. Update business record with logo_url and logo_s3_key

    Expects:
        - user_id (in parameters)
        - media_url (in request body) - WhatsApp Cloud API media URL
        - business_id (optional, in request body) - If not provided, use first business

    Returns:
        - Success: {status: "success", logo_url: "...", message: "..."}
        - Confirmation needed: {status: "needs_confirmation", existing_logo_url: "..."}
        - Error: {status: "failed", error: "..."}
    """
    try:
        # Get user_id from parameters
        user_id = event['parameters'][0]['value']

        # Parse request body
        request_body = parse_bedrock_request_body(event)
        media_url = request_body.get('media_url')
        business_id = request_body.get('business_id')

        print(f"upload_logo called: user_id={user_id}, media_url={media_url}, business_id={business_id}")

        # Validate required fields
        if not media_url:
            return {
                "error": "media_url is required",
                "status": "failed"
            }

        # Get environment variables
        bucket_name = os.environ.get('S3_BUCKET_NAME')

        if not bucket_name:
            return {
                "error": "S3_BUCKET_NAME not configured",
                "status": "failed"
            }

        with get_db_session() as db_session:
            # Get user
            user = db_session.query(User).filter(User.user_id == user_id).first()
            if not user:
                return {
                    "error": "User not found",
                    "status": "failed"
                }

            # Get business (either specified or first business)
            if business_id:
                business = db_session.query(Business).filter(
                    Business.business_id == business_id
                ).first()
                if not business:
                    return {
                        "error": f"Business {business_id} not found",
                        "status": "failed"
                    }
            else:
                return {
                    "error": "No businesses provided. Please create a business first.",
                    "status": "failed"
                }
            
            business_id = business.business_id

            # Download image from WhatsApp Cloud API
            print(f"Downloading image from {media_url}")
            
            # Get WhatsApp access token for authentication
            whatsapp_access_token = os.environ.get('WHATSAPP_ACCESS_TOKEN')
            
            if not whatsapp_access_token:
                return {
                    "error": "WHATSAPP_ACCESS_TOKEN not configured",
                    "status": "failed"
                }
            
            # Download with Bearer token authentication (WhatsApp Cloud API)
            image_bytes, content_type = download_image_from_url(media_url, bearer_token=whatsapp_access_token)

            # Validate image
            is_valid, error_message = validate_image(image_bytes, content_type)
            if not is_valid:
                return {
                    "error": error_message,
                    "status": "failed"
                }

            # Optimize image
            print(f"Optimizing logo for business {business_id}")
            optimized_bytes, metadata = optimize_logo(image_bytes)

            print(f"Logo optimization: {metadata['original_dimensions']} -> {metadata['new_dimensions']}, "
                  f"{metadata['original_size']} bytes -> {metadata['optimized_size']} bytes "
                  f"({metadata['compression_ratio']}% reduction)")

            # Upload to S3
            print(f"Uploading logo to S3 bucket {bucket_name}")
            s3_key, presigned_url = upload_logo_to_s3(optimized_bytes, business_id, bucket_name)

            # Update business record
            business.logo_url = presigned_url
            business.logo_s3_key = s3_key
            business.logo_uploaded_at = datetime.utcnow()
            db_session.commit()

            print(f"Logo uploaded successfully for business {business_id}: {s3_key}")

            return {
                "status": "success",
                "logo_url": str(presigned_url),
                "s3_key": str(s3_key),
                "business_id": str(business_id),
                "business_name": str(business.business_name),
                "optimization_details": {
                    "original_size_kb": str(round(metadata['original_size'] / 1024, 2)),
                    "optimized_size_kb": str(round(metadata['optimized_size'] / 1024, 2)),
                    "dimensions": f"{metadata['new_dimensions'][0]}x{metadata['new_dimensions'][1]}"
                },
                "message": f"Logo uploaded successfully for {str(business.business_name)}"
            }

    except Exception as e:
        print(f"Error in upload_logo: {e}")
        import traceback
        traceback.print_exc()
        return {
            "error": f"Failed to upload logo: {str(e)}",
            "status": "failed"
        }

def create_product(event):
    """
    Creates a new product.
    
    Expects in request body:
        - business_id: str (required)
        - name: str (required)
        - unit_price: float (required)
        - description: str (optional)
        - stock: int (optional, default 0)
        - unit_cost: float (optional)
        - category: str (optional)
        - tags: list (optional)
        - low_stock_threshold: int (optional, default 10)
    """
    try:
        from rvlib.services.product_service import ProductService
        
        request_body = event.get('requestBody', {}).get('content', {}).get('application/json', {})
        properties = {p['name']: p['value'] for p in request_body.get('properties', [])}
        
        business_id = properties.get('business_id')
        name = properties.get('name')
        unit_price_str = properties.get('unit_price')
        description = properties.get('description')
        stock_str = properties.get('stock')
        unit_cost_str = properties.get('unit_cost')
        category = properties.get('category')
        tags = properties.get('tags')  # Should be a list
        low_stock_threshold_str = properties.get('low_stock_threshold')
        
        if not business_id or not name or unit_price_str is None:
             return {"error": "business_id, name and unit_price are required", "status": "failed"}

        try:
            unit_price = float(unit_price_str)
        except (ValueError, TypeError):
            return {"error": "unit_price must be a valid number", "status": "failed"}

        stock = int(stock_str) if stock_str is not None else 0
        unit_cost = float(unit_cost_str) if unit_cost_str is not None else None
        low_stock_threshold = int(low_stock_threshold_str) if low_stock_threshold_str is not None else 3

        with get_db_session() as session:
            product_service = ProductService(session)
            
            # Check for business existence/ownership? 
            # Ideally yes, but assuming business_id validity for now or service will handle fk error
            
            try:
                product = product_service.create_product(
                    business_id=business_id,
                    name=name,
                    unit_price=unit_price,
                    description=description,
                    stock=stock,
                    unit_cost=unit_cost,
                    category=category,
                    tags=tags,
                    low_stock_threshold=low_stock_threshold
                )
            except ValueError as ve:
                return {"error": str(ve), "status": "failed"}
            
            return {
                "message": f"Product '{name}' created successfully with code {product.product_code}",
                "product_id": str(product.product_id),
                "product_code": product.product_code,
                "name": product.name,
                "unit_price": float(product.unit_price),
                "unit_cost": float(product.unit_cost) if product.unit_cost else None,
                "stock": product.stock,
                "category": product.category,
                "tags": product.tags,
                "low_stock_threshold": product.low_stock_threshold,
                "status": "success"
            }

    except Exception as e:
        print(f"Error in create_product: {e}")
        return {"error": str(e), "status": "failed"}

def batch_create_products(event):
    """
    Creates multiple products.
    """
    try:
        from rvlib.services.product_service import ProductService
        
        request_body = parse_bedrock_request_body(event)
        business_id = request_body.get('business_id')
        products = request_body.get('products')
        
        if not business_id or not products:
             return {"error": "business_id and products list are required", "status": "failed"}

        # Bedrock sends complex types as JSON strings, parse if needed
        if isinstance(products, str):
            try:
                products = json.loads(products)
            except json.JSONDecodeError as e:
                return {"error": f"Invalid products JSON: {str(e)}", "status": "failed"}
        
        if not isinstance(products, list):
             return {"error": "products must be a list", "status": "failed"}

        with get_db_session() as session:
            product_service = ProductService(session)
            
            result = product_service.batch_create_products(business_id, products)
            
            created_list = []
            for p in result['created']:
                created_list.append({
                    "product_id": str(p.product_id),
                    "product_code": p.product_code,
                    "name": p.name,
                    "unit_price": float(p.unit_price)
                })

            # Use the new helper to format the SUCCESS message (we can reuse the confirmation format)
            from rvlib.helpers.confirmation_messages import format_batch_products_confirmation
            # Pass products list to the formatter. The formatter expecting 'products' key.
            # We strip the "Confirm?" part for the success message.
            formatted_summary = format_batch_products_confirmation({'products': created_list})
            cleaned_message = formatted_summary.split('I\'ll process')[1].replace('Confirm? (Yes/No)', '').strip()
            if cleaned_message.startswith(':'): cleaned_message = cleaned_message[1:].strip()
            
            final_message = f"Successfully added {len(created_list)} products:\n{cleaned_message}"

            return {
                "message": final_message,
                "created_count": len(created_list),
                "products": created_list,
                "errors": result['errors'],
                "status": "success"
            }

    except Exception as e:
        print(f"Error in batch_create_products: {e}")
        return {"error": str(e), "status": "failed"}

def update_product(event):
    """Update product details."""
    try:
        product_id = next(p['value'] for p in event.get('parameters', []) if p['name'] == 'product_id')
        request_body = parse_bedrock_request_body(event)
        
        with get_db_session() as session:
            service = ProductService(session)
            
            product = service.update_product(
                product_id=product_id,
                name=request_body.get('name'),
                unit_price=float(request_body['unit_price']) if request_body.get('unit_price') is not None else None,
                description=request_body.get('description'),
                stock=int(request_body['stock']) if request_body.get('stock') is not None else None
            )
            
            return {
                "message": f"Product updated successfully.",
                "product_id": str(product.product_id),
                "name": product.name,
                "unit_price": float(product.unit_price),
                "stock": product.stock,
                "status": "success"
            }
    except Exception as e:
        print(f"Error in update_product: {e}")
        return {"error": str(e), "status": "failed"}

def delete_product(event):
    """Delete a product."""
    try:
        product_id = next(p['value'] for p in event.get('parameters', []) if p['name'] == 'product_id')
        
        with get_db_session() as session:
            service = ProductService(session)
            service.delete_product(product_id)
            
            return {
                "message": "Product deleted successfully",
                "status": "success"
            }
    except Exception as e:
        print(f"Error in delete_product: {e}")
        return {"error": str(e), "status": "failed"}

def get_products(event):
    """List products for a business with optional search and category filter."""
    try:
        parameters = event.get('parameters', [])
        params = {p['name']: p['value'] for p in parameters}
        
        business_id = params.get('business_id')
        search_query = params.get('search_query')
        category = params.get('category')
        
        if not business_id:
            return {"error": "business_id is required", "status": "failed"}
        
        with get_db_session() as session:
            service = ProductService(session)
            products = service.get_products_by_business(
                business_id=business_id,
                search_query=search_query,
                category=category
            )
            
            products_list = []
            for p in products:
                is_low_stock = p.stock < p.low_stock_threshold if p.low_stock_threshold else False
                products_list.append({
                    "product_id": str(p.product_id),
                    "product_code": p.product_code,
                    "name": p.name,
                    "description": p.description,
                    "unit_price": float(p.unit_price),
                    "unit_cost": float(p.unit_cost) if p.unit_cost else None,
                    "stock": p.stock,
                    "category": p.category,
                    "tags": p.tags,
                    "low_stock_threshold": p.low_stock_threshold,
                    "is_low_stock": is_low_stock,
                    "is_active": p.is_active
                })
            
            return {
                "products": products_list,
                "count": len(products_list),
                "status": "success"
            }
    
    except Exception as e:
        print(f"Error in get_products: {e}")
        return {"error": str(e), "status": "failed"}

def lambda_handler(event, context):
    """
    Main entry point for the Lambda function.
    Routes API requests to appropriate handlers.

    REMAINING FUNCTIONS:
    - update_user_name: Captures user's name from conversation
    - create_business: Creates a business with agent-extracted details
    - get_business_categories: Returns available categories
    - get_user_businesses: Lists user's businesses
    - record_transaction: Records manual transactions (expenses/income)
    """
    response_body = {}
    api_path = event.get('apiPath', '')
    http_method = event.get('httpMethod', '')
    
    print(f"Received {http_method} request for: {api_path}")
    print(f"Event: {json.dumps(event)}")
    
    try:
        # Route to appropriate handler
        if api_path == '/users/update-name' and http_method == 'PATCH':
            response_body = update_user_name(event)

        elif api_path == '/users/update-name' and http_method == 'GET':
            response_body = get_user_profile(event)

        elif api_path == '/businesses' and http_method == 'POST':
            response_body = create_business(event)
            
        elif api_path == '/business-categories' and http_method == 'GET':
            response_body = get_business_categories(event)
            
        elif api_path == '/users/businesses' and http_method == 'GET':
            response_body = get_user_businesses(event)

        elif api_path == '/businesses/update' and http_method == 'PATCH':
            response_body = update_business(event)

        elif api_path == '/businesses/next-document-number' and http_method == 'GET':
            response_body = get_next_document_number(event)

        elif api_path == '/businesses/next-invoice-number' and http_method == 'GET':
            # Legacy endpoint - kept for backward compatibility
            response_body = get_next_invoice_number(event)

        elif api_path == '/businesses/set-invoice-start' and http_method == 'POST':
            response_body = set_invoice_start_number(event)

        elif api_path == '/businesses/next-receipt-number' and http_method == 'GET':
            # Legacy endpoint - kept for backward compatibility
            response_body = get_next_receipt_number(event)

        elif api_path == '/transactions/record' and http_method == 'POST':
            response_body = record_transaction(event)

        elif api_path == '/transactions' and http_method == 'GET':
            response_body = get_transactions(event)

        elif api_path == '/classifications' and http_method == 'GET':
            response_body = get_classifications(event)

        elif api_path == '/businesses/upload-logo' and http_method == 'POST':
            response_body = upload_logo(event)

        # Product Management
        elif api_path == '/products' and http_method == 'GET':
            response_body = get_products(event)
        elif api_path == '/products/create' and http_method == 'POST':
            response_body = create_product(event)
        elif api_path == '/products/batch-create' and http_method == 'POST':
            response_body = batch_create_products(event)
        elif api_path == '/products/update' and http_method == 'PATCH':
            response_body = update_product(event)
        elif api_path == '/products/delete' and http_method == 'DELETE':
            response_body = delete_product(event)

        else:
            response_body = {
                "error": f"Unsupported API path: {api_path} with method {http_method}"
            }
            
    except Exception as e:
        import traceback
        print(f"Error processing request: {str(e)}")
        traceback.print_exc()
        response_body = {
            "error": f"Internal server error: {str(e)}"
        }
    
    # Build response in Bedrock Agent format
    action_response = {
        'messageVersion': '1.0',
        'response': {
            'actionGroup': event.get('actionGroup', 'ActionGroup'),  # Will be UserManagement, BusinessManagement, or TransactionManagement
            'apiPath': api_path,
            'httpMethod': http_method,
            'httpStatusCode': 200,
            'responseBody': {
                'application/json': {
                    'body': json.dumps(response_body, default=str)
                }
            }
        }
    }
    
    print(f"Returning response: {json.dumps(action_response)}")
    return action_response