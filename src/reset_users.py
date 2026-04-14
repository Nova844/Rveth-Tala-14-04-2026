"""
Script to delete specific users by phone number.
MANDATORY: Uses SQLAlchemy cascade delete to remove all associated data.
"""
import os
import sys
import argparse
from sqlalchemy.orm import Session
from sqlalchemy import select

# Add layers/common/python to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'layers', 'common', 'python'))

from rvlib.database import get_db_engine
from rvlib.models.user import User

def reset_users(phone_numbers):
    """Delete users by phone number and all their associated data."""
    engine = get_db_engine()
    
    # Process phone numbers: search for BOTH raw and whatsapp: prefixed formats
    # to ensure we capture users regardless of how they were stored.
    search_queries = []
    for num in phone_numbers:
        raw_num = num.replace('whatsapp:', '')
        prefixed_num = f"whatsapp:{raw_num}"
        search_queries.extend([raw_num, prefixed_num])

    # Remove duplicates
    search_queries = list(set(search_queries))

    print(f"⚠️  WARNING: This will PERMANENTLY DELETE users matching these numbers and ALL their data!")
    print(f"Targets to check: {', '.join(phone_numbers)}")
    
    response = input("Are you absolutely sure? Type 'yes' to continue: ")

    if response.lower() != 'yes':
        print("Aborted.")
        return

    with Session(engine) as session:
        try:
            # Find users
            stmt = select(User).where(User.whatsapp_phone_number.in_(search_queries))
            users = session.scalars(stmt).all()
            
            if not users:
                print("No matching users found.")
                return
            
            found_numbers = [u.whatsapp_phone_number for u in users]
            print(f"Found {len(users)} user(s): {', '.join(found_numbers)}")
            
            # Delete users - cascade takes care of the rest
            for user in users:
                print(f"Deleting user: {user.whatsapp_phone_number} ({user.user_id})")
                session.delete(user)
            
            session.commit()
            print("✅ Users and all associated data deleted successfully!")
            
        except Exception as e:
            session.rollback()
            print(f"Error deleting users: {e}")
            raise

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Delete users by phone number(s).")
    parser.add_argument("phone_numbers", nargs="+", help="Phone numbers to delete (with or without 'whatsapp:' prefix)")
    args = parser.parse_args()
    
    reset_users(args.phone_numbers)
