#!/usr/bin/env python3
"""Create default admin user."""

import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlmodel import Session
from app.database import get_session
from app.config import settings, DatabaseType
from app.models import UserCreate, UserRole
from app.crud import UserCRUD

def main():
    """Create default admin user."""
    print("Creating default admin user...")
    print(f"Using database: {settings.DATABASE_TYPE.value}")
    
    try:
        session = None
        if settings.DATABASE_TYPE == DatabaseType.POSTGRESQL:
            session = next(get_session())
        
        # Check if admin user already exists
        existing_user = UserCRUD.get_by_email(session, "admin@example.com")
        if existing_user:
            print("✅ Admin user already exists!")
            return
        
        # Create admin user
        admin_user = UserCreate(
            email="admin@example.com",
            password="admin123",
            role=UserRole.ADMIN
        )
        
        db_user = UserCRUD.create(session, admin_user)
        user_email = db_user.email if hasattr(db_user, 'email') else "admin@example.com"
        print(f"✅ Admin user created: {user_email}")
        print("   Email: admin@example.com")
        print("   Password: admin123")
        
    except Exception as e:
        print(f"❌ Error creating admin user: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()