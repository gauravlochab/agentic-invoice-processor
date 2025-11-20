"""
Create test users for manual testing.
Run: DATABASE_URL="postgresql://postgres:postgres@localhost:5433/invoice_agent" python create_test_user.py
"""
import os
import uuid

os.environ["DATABASE_URL"] = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5433/invoice_agent")
os.environ["OPENAI_API_KEY"] = os.getenv("OPENAI_API_KEY", "sk-dummy")

from app.db.base import SessionLocal
from app.db.models import User
from app.core.security import hash_password

db = SessionLocal()

# Create test users for all roles
users = [
    {'email': 'admin@test.com', 'name': 'Admin User', 'role': 'admin', 'password': 'test123'},
    {'email': 'accuracy@test.com', 'name': 'Accuracy Reviewer', 'role': 'accuracy', 'password': 'test123'},
    {'email': 'compliance@test.com', 'name': 'Compliance Reviewer', 'role': 'compliance', 'password': 'test123'},
    {'email': 'senior@test.com', 'name': 'Senior Reviewer', 'role': 'senior', 'password': 'test123'},
]

print("Creating test users...\n")

for u in users:
    # Check if user already exists
    existing = db.query(User).filter(User.email == u['email']).first()
    if existing:
        print(f"⚠ User {u['email']} already exists, skipping")
        continue
    
    user = User(
        id=uuid.uuid4(),
        email=u['email'],
        name=u['name'],
        role=u['role'],
        hashed_password=hash_password(u['password'])
    )
    db.add(user)
    print(f"✓ Created {u['role']} user: {u['email']}")

db.commit()

print("\n✅ Test users created successfully!")
print("\nLogin credentials (all use password 'test123'):")
for u in users:
    print(f"  {u['role']:12} - {u['email']}")

print("\n📝 Note: Store these credentials for frontend testing!")
