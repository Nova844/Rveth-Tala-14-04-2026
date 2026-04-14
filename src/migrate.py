import os
import sys
from sqlalchemy import text

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'layers', 'common', 'python'))


from rvlib.database import get_db_engine
from rvlib.models import Base  # must include the new table model!

def apply_additive_migrations():
    engine = get_db_engine()
    # This will create any tables that don't exist, but won't drop or modify existing ones
    Base.metadata.create_all(engine)
    print("✅ Schema updated: any missing tables were created.")

if __name__ == "__main__":
    apply_additive_migrations()