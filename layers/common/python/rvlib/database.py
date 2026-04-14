"""
This module provides database connectivity for the application.

It supports two modes of operation:
1.  **AWS Lambda Environment:** Connects to an RDS PostgreSQL database by fetching
    credentials securely from AWS Secrets Manager.
2.  **Local Development:** Connects to a local PostgreSQL database using a
    `DATABASE_URL` environment variable from a `.env` file.

The engine and session objects are cached globally for performance.
"""
import boto3
import json
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# This will be set by the Lambda environment variables from Terraform
DB_SECRET_ARN = os.environ.get("DB_SECRET_ARN") 

_engine = None
_Session = None

def get_db_engine():
    """Creates a reusable database engine."""
    global _engine
    if _engine:
        return _engine

    if not DB_SECRET_ARN:
        # This branch is for LOCAL testing, reading from a local .env file
        print("DB_SECRET_ARN not found, attempting local connection...")
        from dotenv import load_dotenv
        load_dotenv() # Looks for a .env file
        db_url = os.environ.get("DATABASE_URL")
        print(f"Using local DATABASE_URL: {db_url}")
        if not db_url:
            raise ValueError("DATABASE_URL must be set in .env for local development")
    else:
        # This branch is for AWS Lambda execution
        print(f"Fetching credentials from Secrets Manager: {DB_SECRET_ARN}")
        secrets_client = boto3.client('secretsmanager')
        response = secrets_client.get_secret_value(SecretId=DB_SECRET_ARN)
        creds = json.loads(response['SecretString'])
        
        db_url = (
            f"postgresql+psycopg2://{creds['username']}:{creds['password']}"
            f"@{creds['host']}:{creds['port']}/{creds['dbname']}"
        )
    
    _engine = create_engine(db_url)
    return _engine

def get_db_session():
    """Creates a new database session."""
    global _Session
    if not _Session:
        engine = get_db_engine()
        _Session = sessionmaker(bind=engine)
    
    return _Session()