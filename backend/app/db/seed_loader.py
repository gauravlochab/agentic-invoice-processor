"""
Database seed loader for development.
Creates test users with different roles.
"""
import uuid
from app.db.base import Base, SessionLocal, engine
from app.db.models import User
from app.core.security import hash_password


def seed_users():
    """Create test users for development."""
    db = SessionLocal()
    try:
        # Check if users already exist
        existing = db.query(User).first()
        if existing:
            print("Users already exist, skipping seed")
            return
        
        users = [
            {
                "email": "admin@example.com",
                "name": "Admin User",
                "password": "password",
                "role": "admin"
            },
            {
                "email": "accuracy@example.com",
                "name": "Accuracy Reviewer",
                "password": "password",
                "role": "accuracy"
            },
            {
                "email": "compliance@example.com",
                "name": "Compliance Reviewer",
                "password": "password",
                "role": "compliance"
            },
            {
                "email": "senior@example.com",
                "name": "Senior Reviewer",
                "password": "password",
                "role": "senior"
            }
        ]
        
        for user_data in users:
            password = user_data.pop("password")
            user = User(
                id=uuid.uuid4(),
                **user_data,
                hashed_password=hash_password(password)
            )
            db.add(user)
        
        db.commit()
        print(f"✅ Created {len(users)} test users")
        print("Login credentials: <email> / password")
        
    except Exception as e:
        print(f"❌ Error seeding database: {e}")
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    print("Seeding database...")
    seed_users()
    print("Done!")
