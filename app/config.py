"""Application configuration settings."""

import os
from typing import Optional
from enum import Enum

class DatabaseType(str, Enum):
    """Supported database types."""
    COUCHDB = "couchdb"
    POSTGRESQL = "postgresql"

class VectorDatabaseType(str, Enum):
    """Supported vector database types."""
    FAISS = "faiss"
    PGVECTOR = "pgvector"
    CHROMA = "chroma"

class Settings:
    """Application settings loaded from environment variables."""
    
    # Database Configuration
    DATABASE_TYPE: DatabaseType = DatabaseType(os.getenv("DATABASE_TYPE", "couchdb"))
    
    # Vector Database Configuration
    VECTOR_DB_TYPE: VectorDatabaseType = VectorDatabaseType(os.getenv("VECTOR_DB_TYPE", "faiss"))
    
    # CouchDB Configuration (default/embedded)
    COUCHDB_URL: str = os.getenv("COUCHDB_URL", "http://localhost:5984")
    COUCHDB_DATABASE: str = os.getenv("COUCHDB_DATABASE", "datacurator")
    COUCHDB_USERNAME: str = os.getenv("COUCHDB_USERNAME", "admin")
    COUCHDB_PASSWORD: str = os.getenv("COUCHDB_PASSWORD", "admin")
    
    # PostgreSQL Configuration (alternative)
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", 
        "postgresql://postgres:postgres@localhost:5432/datacurator"
    )
    
    # pgvector Configuration
    PGVECTOR_URL: str = os.getenv(
        "PGVECTOR_URL",
        "postgresql://postgres:postgres@localhost:5432/datacurator_vectors"
    )
    
    # Chroma Configuration
    CHROMA_HOST: str = os.getenv("CHROMA_HOST", "localhost")
    CHROMA_PORT: int = int(os.getenv("CHROMA_PORT", "8000"))
    CHROMA_COLLECTION: str = os.getenv("CHROMA_COLLECTION", "datacurator_embeddings")
    
    # Redis
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    
    # Security
    SECRET_KEY: str = os.getenv("SECRET_KEY", "your-secret-key-change-in-production")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # File storage
    DATA_PATH: str = os.getenv("DATA_PATH", "./data")
    FAISS_INDEX_PATH: str = os.getenv("FAISS_INDEX_PATH", "./faiss_indexes")
    
    # ML Models
    EMBEDDING_DIM: int = 512  # ResNet18 feature dimension
    
    # API
    API_V1_STR: str = "/api/v1"
    
    # File upload limits
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 10MB
    ALLOWED_EXTENSIONS: set = {".jpg", ".jpeg", ".png", ".bmp", ".tiff"}

settings = Settings()

# Ensure directories exist
os.makedirs(settings.DATA_PATH, exist_ok=True)
os.makedirs(settings.FAISS_INDEX_PATH, exist_ok=True)