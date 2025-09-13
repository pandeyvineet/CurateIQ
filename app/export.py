"""Export functionality for datasets in various formats."""

import json
import csv
import io
from datetime import datetime
from typing import List, Dict, Any, Optional
from sqlmodel import Session, select

from app.config import settings, DatabaseType
from app.models import Dataset, Item, Label
from app.crud import DatasetCRUD
from app.couchdb_models import CouchDBOperations

class COCOExporter:
    """Export dataset in COCO format."""
    
    @staticmethod
    def export(session: Optional[Session], dataset_id) -> Dict[str, Any]:
        """Export dataset in COCO JSON format."""
        dataset = DatasetCRUD.get(session, dataset_id)
        if not dataset:
            raise ValueError("Dataset not found")
        
        dataset_name = dataset.name if hasattr(dataset, 'name') else dataset.get('name')
        
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            # Get all labeled items from CouchDB
            items = CouchDBOperations.find_documents("item", {"dataset_id": str(dataset_id)})
            labels = CouchDBOperations.find_documents("label", {"dataset_id": str(dataset_id)})
            
            # Create label lookup
            label_lookup = {}
            for label_doc in labels:
                label_lookup[label_doc["item_id"]] = label_doc["label"]
            
            # Filter only labeled items
            labeled_items = [(item, label_lookup.get(item["_id"])) for item in items if item["_id"] in label_lookup]
        else:
            # PostgreSQL implementation
            statement = select(Item, Label.label).join(
                Label, Item.id == Label.item_id
            ).where(Item.dataset_id == dataset_id)
            
            labeled_items = session.exec(statement).all()
        
        # Build COCO structure
        coco_data = {
            "info": {
                "description": f"Dataset: {dataset_name}",
                "version": "1.0",
                "year": datetime.now().year,
                "contributor": "Data Curator MVP",
                "date_created": datetime.now().isoformat()
            },
            "licenses": [
                {
                    "id": 1,
                    "name": "Unknown",
                    "url": ""
                }
            ],
            "images": [],
            "annotations": [],
            "categories": []
        }
        
        # Collect unique categories
        categories = set()
        for item, label in labeled_items:
            if label:
                categories.add(label)
        
        # Add categories
        category_map = {}
        for i, category in enumerate(sorted(categories)):
            category_id = i + 1
            category_map[category] = category_id
            coco_data["categories"].append({
                "id": category_id,
                "name": category,
                "supercategory": ""
            })
        
        # Add images and annotations
        for item, label in labeled_items:
            if not label:
                continue
                
            if isinstance(item, dict):
                image_id = item["_id"]
                filename = item["filename"]
                uploaded_at = item["uploaded_at"]
            else:
                image_id = item.id
                filename = item.filename
                uploaded_at = item.uploaded_at.isoformat()
            
            # Add image
            coco_data["images"].append({
                "id": image_id,
                "width": 224,  # Default size - TODO: get actual dimensions
                "height": 224,
                "file_name": filename,
                "license": 1,
                "date_captured": uploaded_at
            })
            
            # Add annotation (image-level classification)
            coco_data["annotations"].append({
                "id": len(coco_data["annotations"]) + 1,
                "image_id": image_id,
                "category_id": category_map[label],
                "bbox": [0, 0, 224, 224],  # Full image bbox for classification
                "area": 224 * 224,
                "iscrowd": 0
            })
        
        return coco_data

class CSVExporter:
    """Export dataset in CSV format."""
    
    @staticmethod
    def export(session: Optional[Session], dataset_id) -> str:
        """Export dataset in CSV format."""
        dataset = DatasetCRUD.get(session, dataset_id)
        if not dataset:
            raise ValueError("Dataset not found")
        
        if settings.DATABASE_TYPE == DatabaseType.COUCHDB:
            # Get all items and labels from CouchDB
            items = CouchDBOperations.find_documents("item", {"dataset_id": str(dataset_id)})
            labels = CouchDBOperations.find_documents("label", {"dataset_id": str(dataset_id)})
            
            # Create label lookup
            label_lookup = {}
            label_date_lookup = {}
            for label_doc in labels:
                label_lookup[label_doc["item_id"]] = label_doc["label"]
                label_date_lookup[label_doc["item_id"]] = label_doc["created_at"]
            
            results = []
            for item in items:
                human_label = label_lookup.get(item["_id"])
                labeled_at = label_date_lookup.get(item["_id"])
                results.append((item, human_label, labeled_at))
        else:
            # PostgreSQL implementation
            statement = select(Item, Label.label, Label.created_at).outerjoin(
                Label, Item.id == Label.item_id
            ).where(Item.dataset_id == dataset_id)
            
            results = session.exec(statement).all()
        
        # Create CSV content
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow([
            "item_id",
            "filename",
            "uploaded_at",
            "proposed_label",
            "proposed_confidence",
            "human_label",
            "labeled_at",
            "labeled"
        ])
        
        # Write data rows
        for item, human_label, labeled_at in results:
            if isinstance(item, dict):
                item_id = item["_id"]
                filename = item["filename"]
                uploaded_at = item["uploaded_at"]
                proposed_label = item.get("proposed_label", "")
                proposed_confidence = item.get("proposed_confidence", "")
                labeled = item.get("labeled", False)
            else:
                item_id = item.id
                filename = item.filename
                uploaded_at = item.uploaded_at.isoformat()
                proposed_label = item.proposed_label or ""
                proposed_confidence = item.proposed_confidence or ""
                labeled = item.labeled
            
            writer.writerow([
                item_id,
                filename,
                uploaded_at,
                proposed_label,
                proposed_confidence,
                human_label or "",
                labeled_at if labeled_at else "",
                labeled
            ])
        
        return output.getvalue()

def export_dataset(session: Optional[Session], dataset_id, format_type: str) -> Any:
    """Export dataset in specified format."""
    if format_type.lower() == "coco":
        return COCOExporter.export(session, dataset_id)
    elif format_type.lower() == "csv":
        return CSVExporter.export(session, dataset_id)
    else:
        raise ValueError(f"Unsupported export format: {format_type}")