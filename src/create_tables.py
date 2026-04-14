"""
This script initializes the database by creating all tables defined in the
SQLAlchemy ORM models.

It is designed to be run from the command line. It connects to the database
using the settings from the rvlib.database module, which can be configured
for either a local development environment (via .env file) or a deployed
AWS environment (via Secrets Manager).

Usage:
    python src/create_tables.py
"""
import sys
import os

# Add the layers/common/python directory to Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'layers', 'common', 'python')))

from rvlib.database import get_db_engine
from rvlib.models import Base

def create_all_tables():
    """
    Connects to the database and creates all tables based on the imported models.
    """
    print("Connecting to the database...")
    try:
        engine = get_db_engine()
        print("Database engine created successfully.")
        
        print("Creating all tables...")
        # The Base object contains the metadata of all tables that inherit from it.
        # create_all() issues CREATE TABLE statements for all tables that don't exist.
        Base.metadata.create_all(engine)
        
        print("✅ All tables created successfully (if they didn't already exist).")
    except Exception as e:
        print(f"❌ An error occurred: {e}")

if __name__ == "__main__":
    create_all_tables()
