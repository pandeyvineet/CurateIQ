"""Database connection and session management."""

import couchdb
from sqlmodel import SQLModel, create_engine, Session
from typing import Optional, Any, Dict
from app.config import settings, DatabaseType

# CouchDB connection
couch_server = None
couch_db = None

# PostgreSQL engine (fallback)
pg_engine = None

def init_couchdb():
    """Initialize CouchDB connection."""
    global couch_server, couch_db
    try:
        couch_server = couchdb.Server(settings.COUCHDB_URL)
        couch_server.resource.credentials = (settings.COUCHDB_USERNAME, settings.COUCHDB_PASSWORD)
        
        # Create database if it doesn't exist
        if settings.COUCHDB_DATABASE not in couch_server:
            couch_db = couch_server.create(settings.COUCHDB_DATABASE)
        else:
            couch_db = couch_server[settings.COUCHDB_DATABASE]
        
        print(f"✅ Connected to CouchDB: {settings.COUCHDB_URL}/{settings.COUCHDB_DATABASE}")
        return True
    except Exception as e:
        print(f"❌ CouchDB connection failed: {e}")
        return False

def init_postgresql():
    """Initialize PostgreSQL connection."""
    global pg_engine
    try:
        pg_engine = create_engine(
            settings.DATABASE_URL,
            echo=False,
            pool_pre_ping=True,
            pool_recycle=300,
        )
        print(f"✅ Connected to PostgreSQL: {settings.DATABASE_URL}")
        return True
    except Exception as e:
        print(f"❌ PostgreSQL connection failed: {e}")
        return False

def create_db_and_tables():
    """Create database tables/setup."""
    if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
        success = init_couchdb()
        if not success:
            print("Falling back to PostgreSQL...")
            settings.DATABASE_TYPE = DatabaseType.POSTGRESQL
            init_postgresql()
            SQLModel.metadata.create_all(pg_engine)
    else:
        init_postgresql()
        SQLModel.metadata.create_all(pg_engine)

def get_session():
    """Get database session (PostgreSQL only)."""
    if settings.DATABASE_TYPE == DatabaseType.POSTGRESQL:
        with Session(pg_engine) as session:
            yield session
    else:
        # For CouchDB, we'll use direct database operations
        yield None

def get_couchdb():
    """Get CouchDB database instance."""
    global couch_db
    if couch_db is None:
        init_couchdb()
    return couch_db

class CouchDBDocument:
    """Base class for CouchDB documents."""
    
    def __init__(self, doc_type: str, **kwargs):
        self.doc_type = doc_type
        self._id = kwargs.get('_id')
        self._rev = kwargs.get('_rev')
        for key, value in kwargs.items():
            if not key.startswith('_'):
                setattr(self, key, value)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for CouchDB storage."""
        data = {'doc_type': self.doc_type}
        if self._id:
            data['_id'] = self._id
        if self._rev:
            data['_rev'] = self._rev
        
        for key, value in self.__dict__.items():
            if not key.startswith('_') and key != 'doc_type':
                data[key] = value
        
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]):
        """Create instance from CouchDB document."""
        return cls(**data)

# Initialize database on import
create_db_and_tables()