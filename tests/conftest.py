"""
Pytest configuration and fixtures for all tests.
"""
import sys
from pathlib import Path

# Add backend directory to Python path so we can import app modules
backend_path = Path(__file__).parent.parent / "backend"
sys.path.insert(0, str(backend_path))


# Set test environment variables
import os
os.environ["DATABASE_URL"] = "postgresql://postgres:postgres@localhost:5432/invoice_agent_test"
os.environ["JWT_SECRET"] = "test-secret-key-for-testing-only"
os.environ["REDIS_URL"] = "redis://localhost:6379/1"
os.environ["OPENAI_API_KEY"] = "sk-test-dummy-key-for-testing"  # Dummy key for tests
