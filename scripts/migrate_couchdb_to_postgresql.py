#!/usr/bin/env python3
"""Migrate metadata from CouchDB to PostgreSQL."""

import os
import sys
from datetime import datetime

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings, DatabaseType
from app.couchdb_models import CouchDBOperations, CouchUser, CouchDataset, CouchItem, CouchLabel
from app.models import UserCreate, DatasetCreate, LabelCreate, UserRole, DatasetModality
from app.crud import DatasetCRUD, ItemCRUD, LabelCRUD, UserCRUD
from app.database import get_session

def migrate_users():
    """Migrate users from CouchDB to PostgreSQL."""
    print("Migrating users...")
    
    # Get users from CouchDB
    user_docs = CouchDBOperations.find_documents("user")
    
    # Switch to PostgreSQL
    original_db_type = settings.DATABASE_TYPE
    settings.DATABASE_TYPE = DatabaseType.POSTGRESQL
    
    try:
        session = next(get_session())
        migrated_count = 0
        
        for user_doc in user_docs:
            try:
                # Check if user already exists
                existing_user = UserCRUD.get_by_email(session, user_doc["email"])
                if existing_user:
                    print(f"User {user_doc['email']} already exists, skipping...")
                    continue
                
                # Create user in PostgreSQL
                user_create = UserCreate(
                    email=user_doc["email"],
                    password="migrated_user_change_password",  # Temporary password
                    role=UserRole(user_doc["role"])
                )
                
                # Note: We can't migrate the hashed password directly due to security
                # Users will need to reset their passwords after migration
                db_user = UserCRUD.create(session, user_create)
                
                print(f"Migrated user: {user_doc['email']}")
                migrated_count += 1
                
            except Exception as e:
                print(f"Error migrating user {user_doc.get('email', 'unknown')}: {e}")
        
        print(f"Successfully migrated {migrated_count} users")
        
    finally:
        settings.DATABASE_TYPE = original_db_type

def migrate_datasets():
    """Migrate datasets from CouchDB to PostgreSQL."""
    print("Migrating datasets...")
    
    # Get datasets from CouchDB
    dataset_docs = CouchDBOperations.find_documents("dataset")
    
    # Switch to PostgreSQL
    original_db_type = settings.DATABASE_TYPE
    settings.DATABASE_TYPE = DatabaseType.POSTGRESQL
    
    dataset_mapping = {}  # CouchDB ID -> PostgreSQL ID
    
    try:
        session = next(get_session())
        migrated_count = 0
        
        for dataset_doc in dataset_docs:
            try:
                # Create dataset in PostgreSQL
                dataset_create = DatasetCreate(
                    name=dataset_doc["name"],
                    modality=DatasetModality(dataset_doc["modality"])
                )
                
                db_dataset = DatasetCRUD.create(session, dataset_create)
                dataset_mapping[dataset_doc["_id"]] = db_dataset.id
                
                print(f"Migrated dataset: {dataset_doc['name']} ({dataset_doc['_id']} -> {db_dataset.id})")
                migrated_count += 1
                
            except Exception as e:
                print(f"Error migrating dataset {dataset_doc.get('name', 'unknown')}: {e}")
        
        print(f"Successfully migrated {migrated_count} datasets")
        return dataset_mapping
        
    finally:
        settings.DATABASE_TYPE = original_db_type

def migrate_items(dataset_mapping):
    """Migrate items from CouchDB to PostgreSQL."""
    print("Migrating items...")
    
    # Get items from CouchDB
    item_docs = CouchDBOperations.find_documents("item")
    
    # Switch to PostgreSQL
    original_db_type = settings.DATABASE_TYPE
    settings.DATABASE_TYPE = DatabaseType.POSTGRESQL
    
    item_mapping = {}  # CouchDB ID -> PostgreSQL ID
    
    try:
        session = next(get_session())
        migrated_count = 0
        
        for item_doc in item_docs:
            try:
                # Get PostgreSQL dataset ID
                couch_dataset_id = item_doc["dataset_id"]
                pg_dataset_id = dataset_mapping.get(couch_dataset_id)
                
                if not pg_dataset_id:
                    print(f"Dataset {couch_dataset_id} not found in mapping, skipping item...")
                    continue
                
                # Create item in PostgreSQL
                db_item = ItemCRUD.create(
                    session=session,
                    dataset_id=pg_dataset_id,
                    filename=item_doc["filename"],
                    path=item_doc["path"]
                )
                
                # Update with ML predictions if available
                if item_doc.get("proposed_label") or item_doc.get("proposed_confidence"):
                    ItemCRUD.update_predictions(
                        session=session,
                        item_id=db_item.id,
                        label=item_doc.get("proposed_label", "unknown"),
                        confidence=item_doc.get("proposed_confidence", 0.0),
                        embedding=item_doc.get("embedding_vector")
                    )
                
                item_mapping[item_doc["_id"]] = db_item.id
                
                print(f"Migrated item: {item_doc['filename']} ({item_doc['_id']} -> {db_item.id})")
                migrated_count += 1
                
            except Exception as e:
                print(f"Error migrating item {item_doc.get('filename', 'unknown')}: {e}")
        
        print(f"Successfully migrated {migrated_count} items")
        return item_mapping
        
    finally:
        settings.DATABASE_TYPE = original_db_type

def migrate_labels(dataset_mapping, item_mapping):
    """Migrate labels from CouchDB to PostgreSQL."""
    print("Migrating labels...")
    
    # Get labels from CouchDB
    label_docs = CouchDBOperations.find_documents("label")
    
    # Switch to PostgreSQL
    original_db_type = settings.DATABASE_TYPE
    settings.DATABASE_TYPE = DatabaseType.POSTGRESQL
    
    try:
        session = next(get_session())
        migrated_count = 0
        
        for label_doc in label_docs:
            try:
                # Get PostgreSQL item ID
                couch_item_id = label_doc["item_id"]
                pg_item_id = item_mapping.get(couch_item_id)
                
                if not pg_item_id:
                    print(f"Item {couch_item_id} not found in mapping, skipping label...")
                    continue
                
                # Create label in PostgreSQL
                label_create = LabelCreate(
                    label=label_doc["label"],
                    annotator_id=1  # Default to admin user, update as needed
                )
                
                db_label = LabelCRUD.create(session, pg_item_id, label_create)
                
                print(f"Migrated label: {label_doc['label']} for item {pg_item_id}")
                migrated_count += 1
                
            except Exception as e:
                print(f"Error migrating label {label_doc.get('label', 'unknown')}: {e}")
        
        print(f"Successfully migrated {migrated_count} labels")
        
    finally:
        settings.DATABASE_TYPE = original_db_type

def main():
    """Run the complete migration from CouchDB to PostgreSQL."""
    print("Starting CouchDB to PostgreSQL migration...")
    print("=" * 50)
    
    try:
        # Migrate in order: users, datasets, items, labels
        migrate_users()
        print()
        
        dataset_mapping = migrate_datasets()
        print()
        
        item_mapping = migrate_items(dataset_mapping)
        print()
        
        migrate_labels(dataset_mapping, item_mapping)
        print()
        
        print("=" * 50)
        print("Migration completed successfully!")
        print()
        print("IMPORTANT NOTES:")
        print("1. All users have been assigned temporary passwords")
        print("2. Users need to reset their passwords after migration")
        print("3. Vector embeddings may need separate migration")
        print("4. Verify all data integrity after migration")
        
    except Exception as e:
        print(f"Migration failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()