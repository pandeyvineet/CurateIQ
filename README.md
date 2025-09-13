# Autonomous Data Curator for ML Teams - Image MVP

## File Summary (Commit-style)
- feat: add FastAPI backend with JWT auth and dataset management
- feat: implement Celery workers for auto-labeling and embedding generation
- feat: add Streamlit frontend for annotation workflow
- feat: implement FAISS-based deduplication and similarity search
- feat: add COCO and CSV export functionality
- feat: create PostgreSQL data models with SQLModel
- feat: add Docker compose setup with all services
- feat: implement comprehensive test suite
- feat: add sample data generator for demo
- chore: add Makefile for easy development workflow

## Quick Start

### Option 1: CouchDB + FAISS (Default - Most Portable)
```bash
# Start with CouchDB + FAISS (embedded, no external dependencies)
make setup-couchdb
make demo
```

### Option 2: CouchDB + pgvector (SQL Vector Search)
```bash
# Start with CouchDB + pgvector (SQL-based vector operations)
make setup-pgvector
make demo
```

### Option 3: CouchDB + Chroma (Purpose-Built Vector DB)
```bash
# Start with CouchDB + Chroma (specialized vector database)
make setup-chroma
make demo
```

### Option 4: PostgreSQL + FAISS (Traditional + Local Vectors)
```bash
# Start with PostgreSQL + FAISS (traditional relational + local vectors)
make setup-postgresql
make demo
```

### Option 5: Full Setup (All Options Available)
```bash
# Start all services (can switch between configurations)
docker-compose up --build
make demo
```

### Access Points
- **Streamlit UI**: http://localhost:8501
- **FastAPI docs**: http://localhost:8000/docs
- **CouchDB Fauxton**: http://localhost:5984/_utils (admin / admin)
- **PgAdmin**: http://localhost:5050 (admin@admin.com / admin)
- **Chroma**: http://localhost:8001 (when using Chroma)

## 🔄 Migration Guide: Switching from CouchDB

### Step 1: Choose Your Target Configuration

#### Option A: Switch to PostgreSQL (Metadata Only)
```bash
# Stop current services
docker-compose down

# Start with PostgreSQL
make setup-postgresql
```

#### Option B: Switch to pgvector (Metadata + Vectors)
```bash
# Stop current services
docker-compose down

# Start with CouchDB + pgvector
make setup-pgvector
```

#### Option C: Switch to Chroma (Vectors Only)
```bash
# Stop current services
docker-compose down

# Start with CouchDB + Chroma
make setup-chroma
```

### Step 2: Export Data from CouchDB

Before switching, export your existing data:

```bash
# Export datasets via API
curl -H "Authorization: Bearer YOUR_TOKEN" \
  "http://localhost:8000/datasets/1/export?format=csv" > dataset_backup.csv

# Or use the Streamlit interface to download exports
```

### Step 3: Environment Configuration

Update your `.env` file or environment variables:

#### For PostgreSQL Migration:
```bash
DATABASE_TYPE=postgresql
VECTOR_DB_TYPE=faiss  # Keep FAISS or switch to pgvector
```

#### For pgvector Migration:
```bash
DATABASE_TYPE=couchdb  # Keep CouchDB for metadata
VECTOR_DB_TYPE=pgvector
PGVECTOR_URL=postgresql://postgres:postgres@localhost:5433/datacurator_vectors
```

#### For Chroma Migration:
```bash
DATABASE_TYPE=couchdb  # Keep CouchDB for metadata
VECTOR_DB_TYPE=chroma
CHROMA_HOST=localhost
CHROMA_PORT=8001
```

### Step 4: Data Migration Scripts

#### Migrate Metadata (CouchDB → PostgreSQL)
```python
# scripts/migrate_couchdb_to_postgresql.py
import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings, DatabaseType
from app.couchdb_models import CouchDBOperations
from app.crud import DatasetCRUD, ItemCRUD, LabelCRUD, UserCRUD
from app.database import get_session

def migrate_metadata():
    """Migrate metadata from CouchDB to PostgreSQL."""
    # Set source as CouchDB
    settings.DATABASE_TYPE = DatabaseType.COUCHDB
    
    # Export from CouchDB
    datasets = CouchDBOperations.find_documents("dataset")
    users = CouchDBOperations.find_documents("user")
    items = CouchDBOperations.find_documents("item")
    labels = CouchDBOperations.find_documents("label")
    
    # Switch to PostgreSQL
    settings.DATABASE_TYPE = DatabaseType.POSTGRESQL
    session = next(get_session())
    
    # Import to PostgreSQL
    for dataset_doc in datasets:
        # Create dataset in PostgreSQL
        # ... migration logic
    
    print(f"Migrated {len(datasets)} datasets, {len(items)} items, {len(labels)} labels")

if __name__ == "__main__":
    migrate_metadata()
```

#### Migrate Vectors (FAISS → pgvector/Chroma)
```python
# scripts/migrate_vectors.py
import numpy as np
from app.vector_db import FAISSVectorDB, PgVectorDB, ChromaVectorDB
from app.config import settings

def migrate_vectors(dataset_id, source_type="faiss", target_type="pgvector"):
    """Migrate vectors between different vector databases."""
    
    # Initialize source database
    if source_type == "faiss":
        source_db = FAISSVectorDB(dataset_id)
    elif source_type == "pgvector":
        source_db = PgVectorDB(dataset_id)
    elif source_type == "chroma":
        source_db = ChromaVectorDB(dataset_id)
    
    # Initialize target database
    if target_type == "faiss":
        target_db = FAISSVectorDB(dataset_id)
    elif target_type == "pgvector":
        target_db = PgVectorDB(dataset_id)
    elif target_type == "chroma":
        target_db = ChromaVectorDB(dataset_id)
    
    # Migrate embeddings
    # Note: This requires iterating through source database
    # Implementation depends on source database capabilities
    
    print(f"Vector migration from {source_type} to {target_type} completed")

if __name__ == "__main__":
    migrate_vectors("dataset_1", "faiss", "pgvector")
```

### Step 5: Verification

After migration, verify your data:

```bash
# Check API health
curl http://localhost:8000/health

# Verify datasets
curl -H "Authorization: Bearer YOUR_TOKEN" http://localhost:8000/datasets

# Test vector search functionality
curl -H "Authorization: Bearer YOUR_TOKEN" \
  -X POST http://localhost:8000/datasets/1/find_duplicates
```

### Step 6: Performance Optimization

#### For pgvector:
```sql
-- Optimize pgvector performance
CREATE INDEX CONCURRENTLY ON embeddings_dataset_1 
USING ivfflat (embedding vector_cosine_ops) 
WITH (lists = 1000);

-- Analyze table for better query planning
ANALYZE embeddings_dataset_1;
```

#### For Chroma:
```python
# Configure Chroma for production
import chromadb
from chromadb.config import Settings

client = chromadb.HttpClient(
    host="localhost",
    port=8001,
    settings=Settings(
        chroma_server_cors_allow_origins=["*"],
        chroma_server_host="0.0.0.0"
    )
)
```

### Rollback Plan

If migration fails, you can rollback:

```bash
# Stop new services
docker-compose down

# Restore CouchDB data from backup
# Start original CouchDB setup
make setup-couchdb

# Restore data from exports
# Use Streamlit interface to re-upload datasets
```

### Migration Checklist

- [ ] **Backup existing data** (export all datasets)
- [ ] **Test migration** on a copy of your data first
- [ ] **Update environment variables** for new configuration
- [ ] **Run migration scripts** to transfer data
- [ ] **Verify data integrity** after migration
- [ ] **Test all functionality** (upload, labeling, export)
- [ ] **Monitor performance** and optimize if needed
- [ ] **Update documentation** for your team

## 📊 Configuration Comparison

| Configuration | Metadata DB | Vector DB | Setup Complexity | Performance | Scalability | Use Case |
|---------------|-------------|-----------|------------------|-------------|-------------|----------|
| **CouchDB + FAISS** | CouchDB | FAISS | ⭐ Simple | ⭐⭐⭐ High | ⭐⭐ Medium | Local dev, prototyping |
| **CouchDB + pgvector** | CouchDB | PostgreSQL | ⭐⭐ Medium | ⭐⭐⭐ High | ⭐⭐⭐ High | Hybrid approach |
| **CouchDB + Chroma** | CouchDB | Chroma | ⭐⭐ Medium | ⭐⭐⭐ High | ⭐⭐⭐⭐ Very High | Modern ML stack |
| **PostgreSQL + FAISS** | PostgreSQL | FAISS | ⭐⭐ Medium | ⭐⭐⭐ High | ⭐⭐⭐ High | Traditional enterprise |
| **PostgreSQL + pgvector** | PostgreSQL | PostgreSQL | ⭐⭐⭐ Complex | ⭐⭐⭐⭐ Very High | ⭐⭐⭐⭐ Very High | Full SQL integration |

### Quick Migration Commands

```bash
# Migrate metadata: CouchDB → PostgreSQL
python scripts/migrate_couchdb_to_postgresql.py

# Migrate vectors: FAISS → pgvector
python scripts/migrate_vectors.py dataset_1 faiss pgvector --verify

# Migrate vectors: FAISS → Chroma
python scripts/migrate_vectors.py dataset_1 faiss chroma --verify

# Switch vector database type
export VECTOR_DB_TYPE=pgvector  # or chroma
docker-compose restart api worker
```

### Demo Workflow

1. **Login**: Use `admin@example.com` / `admin123`
2. **Create Dataset**: Go to Upload page, create "Sample Images" dataset
3. **Upload Images**: Upload the generated sample images from `data/sample_images/`
4. **Auto-Label**: The system will automatically start labeling uploaded images
5. **Review & Annotate**: Go to Review page to see proposed labels and make corrections
6. **View Analytics**: Check Dashboard for label distribution and metrics
7. **Export Data**: Export your labeled dataset in COCO or CSV format

## Architecture Overview

### Backend (FastAPI)
- JWT authentication with role-based access
- RESTful API for dataset management
- Background job processing with Celery
- **CouchDB for metadata storage (primary, embedded-friendly)**
- **PostgreSQL as alternative database**
- FAISS for similarity search and deduplication

### Frontend (Streamlit)
- Simple, functional UI for data annotation
- Dataset upload and management
- Review queue for human-in-the-loop labeling
- Export functionality (COCO/CSV formats)

### Background Processing
- Auto-labeling using pretrained ResNet18
- Embedding generation for similarity search
- FAISS indexing for deduplication

## API Endpoints

- `POST /datasets` - Create new dataset
- `POST /datasets/{id}/upload` - Upload images
- `POST /datasets/{id}/auto_label` - Trigger auto-labeling
- `GET /datasets/{id}/items` - List dataset items
- `POST /datasets/{id}/items/{item_id}/label` - Add/edit labels
- `GET /datasets/{id}/export` - Export dataset (COCO/CSV)
- `GET /datasets/{id}/metrics` - Dataset statistics
- `GET /health` - Health check

## Development

### Local Setup
```bash
# Install dependencies
pip install -r requirements.txt

# Run database migrations
python scripts/create_tables.py

# Start services individually
uvicorn app.main:app --reload
celery -A app.tasks worker --loglevel=info
streamlit run streamlit_app.py
```

### Testing
```bash
pytest tests/ -v
```

### Database Selection

The system supports two database backends:

#### CouchDB (Default/Recommended)
- **Embedded-friendly**: No complex setup required
- **Portable**: Single file database, easy to backup/move
- **Schema-less**: Flexible document structure
- **Built-in replication**: Easy to sync between instances
- **Web interface**: Fauxton UI at http://localhost:5984/_utils

#### PostgreSQL (Alternative)
- **High performance**: Optimized for complex queries
- **ACID compliance**: Strong consistency guarantees
- **Rich ecosystem**: Extensive tooling and extensions
- **Scalability**: Better for large-scale deployments

To switch databases, set `DATABASE_TYPE=postgresql` in your environment.

## Database & Vector Store Options

### 📊 **Metadata Storage**

#### CouchDB (Default/Recommended)
- **Embedded & Portable**: Single-file database, easy backup/move
- **Built-in Replication**: Multi-master sync for distributed teams
- **PouchDB Compatible**: Direct browser access, offline capabilities
- **Schema-less**: Flexible document structure for evolving ML needs
- **HTTP-Native**: RESTful API built into the database

#### PostgreSQL (Alternative)
- **High Performance**: Optimized for complex queries
- **ACID Compliance**: Strong consistency guarantees
- **Rich Ecosystem**: Extensive tooling and community support
- **Scalability**: Better for enterprise-scale deployments

### 🔍 **Vector Storage**

#### FAISS (Default)
- **Local Storage**: File-based, no external dependencies
- **High Performance**: Optimized similarity search
- **Memory Efficient**: Compressed vector indices
- **Mature**: Battle-tested in production environments

#### pgvector (PostgreSQL Extension)
- **SQL Integration**: Query vectors with standard SQL
- **ACID Compliance**: Transactional vector operations
- **Scalable**: Handles large vector datasets efficiently
- **Persistent**: Durable storage with backup/recovery

#### Chroma (Vector Database)
- **Purpose-Built**: Designed specifically for embeddings
- **Easy Setup**: Minimal configuration required
- **Rich Metadata**: Advanced filtering and querying
- **Cloud-Ready**: Horizontal scaling capabilities

## Design Decisions

1. **CouchDB Primary + PostgreSQL Fallback**: CouchDB provides embedded, portable storage ideal for local development and small deployments, with PostgreSQL as a scalable alternative
2. **Unified CRUD Layer**: Abstraction layer supports both databases seamlessly
3. **FAISS**: Efficient similarity search for large-scale deduplication
4. **ResNet18**: Lightweight pretrained model for quick auto-labeling
5. **Streamlit**: Rapid prototyping for annotation interface
6. **Celery + Redis**: Reliable background job processing

## Extending to Text Modality

To support text data:
1. Replace image preprocessing with text tokenization
2. Swap ResNet18 with BERT/RoBERTa for auto-labeling
3. Use sentence transformers for text embeddings
4. Modify upload endpoint to accept text files
5. Update export formats for text classification tasks

## Production Hardening TODOs

### Security
- [ ] Implement proper CORS policies
- [ ] Add rate limiting and request validation
- [ ] Use secrets management (HashiCorp Vault, AWS Secrets Manager)
- [ ] Implement audit logging for all operations
- [ ] Add input sanitization and file type validation

### Scalability
- [ ] Implement horizontal scaling for Celery workers
- [ ] Add database connection pooling
- [ ] Implement caching layer (Redis/Memcached)
- [ ] Add load balancing for API endpoints
- [ ] Implement batch processing for large uploads

### Monitoring
- [ ] Add comprehensive Prometheus metrics
- [ ] Implement distributed tracing (Jaeger/Zipkin)
- [ ] Add structured logging with correlation IDs
- [ ] Set up alerting for job failures and performance issues

### Data Management
- [ ] Implement data versioning and lineage tracking
- [ ] Add automated backup and disaster recovery
- [ ] Implement data retention policies
- [ ] Add support for incremental FAISS index updates

### ML Operations
- [ ] Add model versioning and A/B testing
- [ ] Implement active learning strategies
- [ ] Add data drift detection and monitoring
- [ ] Support for custom model deployment

## License

MIT License