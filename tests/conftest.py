"""Test configuration and fixtures."""

import pytest
import tempfile
import os
from sqlmodel import SQLModel, create_engine, Session
from fastapi.testclient import TestClient

from app.main import app
from app.database import get_session
from app.models import User, UserRole
from app.auth import get_password_hash

# Test database
TEST_DATABASE_URL = "sqlite:///./test.db"
test_engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})

def get_test_session():
    """Get test database session."""
    with Session(test_engine) as session:
        yield session

# Override the dependency
app.dependency_overrides[get_session] = get_test_session

@pytest.fixture(scope="function")
def session():
    """Create test database session."""
    SQLModel.metadata.create_all(test_engine)
    with Session(test_engine) as session:
        yield session
    SQLModel.metadata.drop_all(test_engine)

@pytest.fixture(scope="function")
def client():
    """Create test client."""
    with TestClient(app) as c:
        yield c

@pytest.fixture
def test_user(session):
    """Create test user."""
    user = User(
        email="test@example.com",
        hashed_password=get_password_hash("testpass"),
        role=UserRole.ADMIN
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user

@pytest.fixture
def auth_headers(client, test_user):
    """Get authentication headers."""
    response = client.post(
        "/auth/login",
        data={"email": "test@example.com", "password": "testpass"}
    )
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

@pytest.fixture
def temp_dir():
    """Create temporary directory for test files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir