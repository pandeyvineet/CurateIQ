"""Unified CRUD operations for both CouchDB and PostgreSQL."""

import json
import os
from typing import List, Optional, Dict, Any, Union
from datetime import datetime
from sqlmodel import Session, select, func
from sqlalchemy import desc

from app.config import settings, DatabaseType
from app.models import (
    Dataset, Item, Label, User, ModelRun,
    DatasetCreate, LabelCreate, UserCreate,
    DatasetResponse, ItemResponse, DatasetMetrics
)
from app.couchdb_models import (
    CouchUser, CouchDataset, CouchItem, CouchLabel, CouchModelRun,
    CouchDBOperations
)
from app.auth import get_password_hash

class UnifiedDatasetCRUD:
    """Unified CRUD operations for datasets."""
    
    @staticmethod
    def create(session: Optional[Session], dataset: DatasetCreate) -> Union[Dataset, str]:
        """Create a new dataset."""
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            couch_dataset = CouchDataset(
                name=dataset.name,
                modality=dataset.modality.value
            )
            dataset_id = CouchDBOperations.save_document(couch_dataset)
            return dataset_id
        else:
            db_dataset = Dataset(
                name=dataset.name,
                modality=dataset.modality
            )
            session.add(db_dataset)
            session.commit()
            session.refresh(db_dataset)
            return db_dataset
    
    @staticmethod
    def get(session: Optional[Session], dataset_id: Union[int, str]) -> Optional[Union[Dataset, CouchDataset]]:
        """Get dataset by ID."""
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            return CouchDBOperations.get_document(str(dataset_id), CouchDataset)
        else:
            return session.get(Dataset, int(dataset_id))
    
    @staticmethod
    def get_all(session: Optional[Session]) -> List[DatasetResponse]:
        """Get all datasets with counts."""
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            datasets = CouchDBOperations.find_documents("dataset")
            results = []
            
            for dataset_doc in datasets:
                # Count items for this dataset
                items = CouchDBOperations.find_documents("item", {"dataset_id": dataset_doc["_id"]})
                labeled_items = [item for item in items if item.get("labeled", False)]
                
                results.append(DatasetResponse(
                    id=dataset_doc["_id"],
                    name=dataset_doc["name"],
                    modality=dataset_doc["modality"],
                    created_at=datetime.fromisoformat(dataset_doc["created_at"]),
                    item_count=len(items),
                    labeled_count=len(labeled_items)
                ))
            return results
        else:
            statement = select(
                Dataset,
                func.count(Item.id).label("item_count"),
                func.sum(func.cast(Item.labeled, int)).label("labeled_count")
            ).outerjoin(Item).group_by(Dataset.id)
            
            results = session.exec(statement).all()
            
            return [
                DatasetResponse(
                    id=dataset.id,
                    name=dataset.name,
                    modality=dataset.modality,
                    created_at=dataset.created_at,
                    item_count=item_count or 0,
                    labeled_count=labeled_count or 0
                )
                for dataset, item_count, labeled_count in results
            ]
    
    @staticmethod
    def get_metrics(session: Optional[Session], dataset_id: Union[int, str]) -> DatasetMetrics:
        """Get dataset metrics and statistics."""
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            items = CouchDBOperations.find_documents("item", {"dataset_id": str(dataset_id)})
            labels = CouchDBOperations.find_documents("label", {"dataset_id": str(dataset_id)})
            
            total_items = len(items)
            labeled_items = len([item for item in items if item.get("labeled", False)])
            
            # Label distribution
            label_distribution = {}
            for label_doc in labels:
                label = label_doc["label"]
                label_distribution[label] = label_distribution.get(label, 0) + 1
            
            # Average confidence
            confidences = [item.get("proposed_confidence") for item in items if item.get("proposed_confidence")]
            avg_confidence = sum(confidences) / len(confidences) if confidences else None
            
            return DatasetMetrics(
                total_items=total_items,
                labeled_items=labeled_items,
                label_distribution=label_distribution,
                avg_confidence=avg_confidence,
                drift_detected=False
            )
        else:
            # PostgreSQL implementation (original)
            total_items = session.exec(
                select(func.count(Item.id)).where(Item.dataset_id == dataset_id)
            ).first() or 0
            
            labeled_items = session.exec(
                select(func.count(Item.id)).where(
                    Item.dataset_id == dataset_id,
                    Item.labeled == True
                )
            ).first() or 0
            
            label_dist_query = select(
                Label.label,
                func.count(Label.id).label("count")
            ).where(Label.dataset_id == dataset_id).group_by(Label.label)
            
            label_results = session.exec(label_dist_query).all()
            label_distribution = {label: count for label, count in label_results}
            
            avg_confidence = session.exec(
                select(func.avg(Item.proposed_confidence)).where(
                    Item.dataset_id == dataset_id,
                    Item.proposed_confidence.isnot(None)
                )
            ).first()
            
            return DatasetMetrics(
                total_items=total_items,
                labeled_items=labeled_items,
                label_distribution=label_distribution,
                avg_confidence=avg_confidence,
                drift_detected=False
            )

class UnifiedItemCRUD:
    """Unified CRUD operations for data items."""
    
    @staticmethod
    def create(session: Optional[Session], dataset_id: Union[int, str], filename: str, path: str) -> Union[Item, str]:
        """Create a new data item."""
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            couch_item = CouchItem(
                dataset_id=str(dataset_id),
                filename=filename,
                path=path
            )
            item_id = CouchDBOperations.save_document(couch_item)
            return item_id
        else:
            db_item = Item(
                dataset_id=int(dataset_id),
                filename=filename,
                path=path
            )
            session.add(db_item)
            session.commit()
            session.refresh(db_item)
            return db_item
    
    @staticmethod
    def get(session: Optional[Session], item_id: Union[int, str]) -> Optional[Union[Item, CouchItem]]:
        """Get item by ID."""
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            return CouchDBOperations.get_document(str(item_id), CouchItem)
        else:
            return session.get(Item, int(item_id))
    
    @staticmethod
    def get_by_dataset(
        session: Optional[Session], 
        dataset_id: Union[int, str], 
        skip: int = 0, 
        limit: int = 100
    ) -> List[ItemResponse]:
        """Get items by dataset with pagination."""
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            items = CouchDBOperations.find_documents("item", {"dataset_id": str(dataset_id)})
            labels = CouchDBOperations.find_documents("label", {"dataset_id": str(dataset_id)})
            
            # Create label lookup
            label_lookup = {}
            for label_doc in labels:
                label_lookup[label_doc["item_id"]] = label_doc["label"]
            
            # Apply pagination
            paginated_items = items[skip:skip + limit]
            
            results = []
            for item_doc in paginated_items:
                results.append(ItemResponse(
                    id=item_doc["_id"],
                    dataset_id=item_doc["dataset_id"],
                    filename=item_doc["filename"],
                    uploaded_at=datetime.fromisoformat(item_doc["uploaded_at"]),
                    proposed_label=item_doc.get("proposed_label"),
                    proposed_confidence=item_doc.get("proposed_confidence"),
                    labeled=item_doc.get("labeled", False),
                    human_label=label_lookup.get(item_doc["_id"])
                ))
            return results
        else:
            statement = select(Item, Label.label).outerjoin(
                Label, Item.id == Label.item_id
            ).where(Item.dataset_id == dataset_id).offset(skip).limit(limit)
            
            results = session.exec(statement).all()
            
            return [
                ItemResponse(
                    id=item.id,
                    dataset_id=item.dataset_id,
                    filename=item.filename,
                    uploaded_at=item.uploaded_at,
                    proposed_label=item.proposed_label,
                    proposed_confidence=item.proposed_confidence,
                    labeled=item.labeled,
                    human_label=label
                )
                for item, label in results
            ]
    
    @staticmethod
    def update_predictions(
        session: Optional[Session], 
        item_id: Union[int, str], 
        label: str, 
        confidence: float,
        embedding: Optional[List[float]] = None
    ):
        """Update item with model predictions."""
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            updates = {
                "proposed_label": label,
                "proposed_confidence": confidence
            }
            if embedding:
                updates["embedding_vector"] = json.dumps(embedding)
            CouchDBOperations.update_document(str(item_id), updates)
        else:
            item = session.get(Item, int(item_id))
            if item:
                item.proposed_label = label
                item.proposed_confidence = confidence
                if embedding:
                    item.embedding_vector = json.dumps(embedding)
                session.add(item)
                session.commit()
    
    @staticmethod
    def get_unlabeled(session: Optional[Session], dataset_id: Union[int, str], limit: int = 10) -> List[Union[Item, Dict]]:
        """Get unlabeled items for annotation."""
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            items = CouchDBOperations.find_documents("item", {"dataset_id": str(dataset_id)})
            unlabeled = [item for item in items if not item.get("labeled", False)]
            # Sort by confidence (highest first)
            unlabeled.sort(key=lambda x: x.get("proposed_confidence", 0), reverse=True)
            return unlabeled[:limit]
        else:
            statement = select(Item).where(
                Item.dataset_id == dataset_id,
                Item.labeled == False
            ).order_by(desc(Item.proposed_confidence)).limit(limit)
            
            return session.exec(statement).all()

class UnifiedLabelCRUD:
    """Unified CRUD operations for labels."""
    
    @staticmethod
    def create(session: Optional[Session], item_id: Union[int, str], label_data: LabelCreate) -> Union[Label, str]:
        """Create a new label."""
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            # Get item to get dataset_id
            item = CouchDBOperations.get_document(str(item_id), CouchItem)
            if not item:
                raise ValueError("Item not found")
            
            couch_label = CouchLabel(
                item_id=str(item_id),
                dataset_id=item.dataset_id,
                annotator_id=str(label_data.annotator_id),
                label=label_data.label
            )
            label_id = CouchDBOperations.save_document(couch_label)
            
            # Mark item as labeled
            CouchDBOperations.update_document(str(item_id), {"labeled": True})
            
            return label_id
        else:
            item = session.get(Item, int(item_id))
            if not item:
                raise ValueError("Item not found")
            
            db_label = Label(
                item_id=int(item_id),
                dataset_id=item.dataset_id,
                annotator_id=label_data.annotator_id,
                label=label_data.label
            )
            session.add(db_label)
            
            item.labeled = True
            session.add(item)
            
            session.commit()
            session.refresh(db_label)
            return db_label

class UnifiedUserCRUD:
    """Unified CRUD operations for users."""
    
    @staticmethod
    def create(session: Optional[Session], user: UserCreate) -> Union[User, str]:
        """Create a new user."""
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            couch_user = CouchUser(
                email=user.email,
                hashed_password=get_password_hash(user.password),
                role=user.role.value
            )
            user_id = CouchDBOperations.save_document(couch_user)
            return user_id
        else:
            db_user = User(
                email=user.email,
                hashed_password=get_password_hash(user.password),
                role=user.role
            )
            session.add(db_user)
            session.commit()
            session.refresh(db_user)
            return db_user
    
    @staticmethod
    def get_by_email(session: Optional[Session], email: str) -> Optional[Union[User, CouchUser]]:
        """Get user by email."""
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            users = CouchDBOperations.find_documents("user", {"email": email})
            if users:
                return CouchUser.from_dict(users[0])
            return None
        else:
            statement = select(User).where(User.email == email)
            return session.exec(statement).first()

class UnifiedModelRunCRUD:
    """Unified CRUD operations for model runs."""
    
    @staticmethod
    def create(session: Optional[Session], dataset_id: Union[int, str], model_name: str, params: Dict[str, Any]) -> Union[ModelRun, str]:
        """Create a new model run record."""
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            couch_run = CouchModelRun(
                dataset_id=str(dataset_id),
                model_name=model_name,
                params=json.dumps(params)
            )
            run_id = CouchDBOperations.save_document(couch_run)
            return run_id
        else:
            db_run = ModelRun(
                dataset_id=int(dataset_id),
                model_name=model_name,
                params=json.dumps(params)
            )
            session.add(db_run)
            session.commit()
            session.refresh(db_run)
            return db_run

# Aliases for backward compatibility
DatasetCRUD = UnifiedDatasetCRUD
ItemCRUD = UnifiedItemCRUD
LabelCRUD = UnifiedLabelCRUD
UserCRUD = UnifiedUserCRUD
ModelRunCRUD = UnifiedModelRunCRUD