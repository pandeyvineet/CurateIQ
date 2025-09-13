"""Celery background tasks for ML processing."""

import os
import json
from celery import Celery
from sqlmodel import Session, select
from typing import Optional

from app.config import settings, DatabaseType
from app.database import engine, get_session
from app.models import Item, ModelRun
from app.crud import ItemCRUD, ModelRunCRUD
from app.couchdb_models import CouchDBOperations
from app.ml_utils import get_classifier, get_extractor
from app.vector_db import get_vector_database

# Initialize Celery
celery_app = Celery(
    "datacurator",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.tasks"]
)

# Celery configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
)

@celery_app.task(bind=True)
def auto_label_dataset(self, dataset_id):
    """Auto-label all unlabeled items in a dataset."""
    try:
        session = None
        if settings.DATABASE_TYPE == DatabaseType.POSTGRESQL:
            session = next(get_session())
        
        # Create model run record
        model_run = ModelRunCRUD.create(
            session=session,
            dataset_id=dataset_id,
            model_name="resnet18_imagenet",
            params={"task": "auto_label", "model": "torchvision.resnet18"}
        )
        
        # Get unlabeled items
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            all_items = CouchDBOperations.find_documents("item", {"dataset_id": str(dataset_id)})
            items = [item for item in all_items if not item.get("proposed_label")]
        else:
            statement = select(Item).where(
                Item.dataset_id == dataset_id,
                Item.proposed_label.is_(None)
            )
            items = session.exec(statement).all()
        
        if not items:
            return {"status": "completed", "message": "No items to label", "processed": 0}
        
        classifier = get_classifier()
        processed = 0
        
        for i, item in enumerate(items):
            try:
                # Update task progress
                item_id = item.get("_id") if isinstance(item, dict) else item.id
                self.update_state(
                    state="PROGRESS",
                    meta={"current": i + 1, "total": len(items), "item_id": item_id}
                )
                
                # Get file path
                item_path = item.get("path") if isinstance(item, dict) else item.path
                
                # Check if file exists
                if not os.path.exists(item_path):
                    print(f"File not found: {item_path}")
                    continue
                
                # Get prediction
                label, confidence = classifier.predict(item_path)
                
                # Update item with prediction
                ItemCRUD.update_predictions(
                    session=session,
                    item_id=item_id,
                    label=label,
                    confidence=confidence
                )
                
                processed += 1
                
            except Exception as e:
                print(f"Error processing item {item_id}: {e}")
                continue
        
        model_run_id = model_run if isinstance(model_run, str) else model_run.id
        return {
            "status": "completed",
            "message": f"Auto-labeled {processed} items",
            "processed": processed,
            "model_run_id": model_run_id
        }
        
    except Exception as e:
        return {"status": "failed", "error": str(e)}

@celery_app.task(bind=True)
def generate_embeddings(self, dataset_id):
    """Generate embeddings for all items in a dataset."""
    try:
        session = None
        if settings.DATABASE_TYPE == DatabaseType.POSTGRESQL:
            session = next(get_session())
        
        # Create model run record
        model_run = ModelRunCRUD.create(
            session=session,
            dataset_id=dataset_id,
            model_name="resnet18_features",
            params={"task": "embedding_generation", "model": "torchvision.resnet18"}
        )
        
        # Get items without embeddings
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            all_items = CouchDBOperations.find_documents("item", {"dataset_id": str(dataset_id)})
            items = [item for item in all_items if not item.get("embedding_vector")]
        else:
            statement = select(Item).where(
                Item.dataset_id == dataset_id,
                Item.embedding_vector.is_(None)
            )
            items = session.exec(statement).all()
        
        if not items:
            return {"status": "completed", "message": "No items need embeddings", "processed": 0}
        
        extractor = get_extractor()
        vector_db = get_vector_database(dataset_id)
        processed = 0
        
        for i, item in enumerate(items):
            try:
                # Update task progress
                item_id = item.get("_id") if isinstance(item, dict) else item.id
                self.update_state(
                    state="PROGRESS",
                    meta={"current": i + 1, "total": len(items), "item_id": item_id}
                )
                
                # Get file path
                item_path = item.get("path") if isinstance(item, dict) else item.path
                
                # Check if file exists
                if not os.path.exists(item_path):
                    print(f"File not found: {item_path}")
                    continue
                
                # Extract embedding
                embedding = extractor.extract(item_path)
                if embedding is None:
                    continue
                
                # Update item with embedding
                existing_label = item.get("proposed_label") if isinstance(item, dict) else item.proposed_label
                existing_confidence = item.get("proposed_confidence") if isinstance(item, dict) else item.proposed_confidence
                
                ItemCRUD.update_predictions(
                    session=session,
                    item_id=item_id,
                    label=existing_label or "unknown",
                    confidence=existing_confidence or 0.0,
                    embedding=embedding.tolist()
                )
                
                # Add to vector database
                vector_db.add_embedding(item_id, embedding)
                
                processed += 1
                
            except Exception as e:
                print(f"Error processing item {item_id}: {e}")
                continue
        
        model_run_id = model_run if isinstance(model_run, str) else model_run.id
        return {
            "status": "completed",
            "message": f"Generated embeddings for {processed} items",
            "processed": processed,
            "model_run_id": model_run_id
        }
        
    except Exception as e:
        return {"status": "failed", "error": str(e)}

@celery_app.task
def find_duplicates(dataset_id, threshold: float = 0.95):
    """Find potential duplicates in a dataset using the configured vector database."""
    try:
        vector_db = get_vector_database(dataset_id)
        duplicates = vector_db.find_duplicates(threshold)
        
        return {
            "status": "completed",
            "duplicates": duplicates,
            "clusters_found": len(duplicates),
            "threshold": threshold,
            "vector_db_type": settings.VECTOR_DB_TYPE.value
        }
        
    except Exception as e:
        return {"status": "failed", "error": str(e)}

@celery_app.task
def cleanup_old_files(retention_days: int = 30):
    """Clean up old files based on retention policy."""
    # TODO: Implement file cleanup based on retention policy
    return {"status": "completed", "message": "Cleanup task placeholder"}

# Health check task
@celery_app.task
def health_check():
    """Simple health check task."""
    return {"status": "healthy", "message": "Celery worker is running"}