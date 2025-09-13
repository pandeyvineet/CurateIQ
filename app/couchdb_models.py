"""CouchDB document models and operations."""

import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from enum import Enum
from app.database import CouchDBDocument, get_couchdb
from app.models import UserRole, DatasetModality

class CouchUser(CouchDBDocument):
    """User document for CouchDB."""
    
    def __init__(self, **kwargs):
        super().__init__("user", **kwargs)
        self.email: str = kwargs.get('email', '')
        self.hashed_password: str = kwargs.get('hashed_password', '')
        self.role: str = kwargs.get('role', UserRole.ANNOTATOR.value)
        self.created_at: str = kwargs.get('created_at', datetime.utcnow().isoformat())

class CouchDataset(CouchDBDocument):
    """Dataset document for CouchDB."""
    
    def __init__(self, **kwargs):
        super().__init__("dataset", **kwargs)
        self.name: str = kwargs.get('name', '')
        self.modality: str = kwargs.get('modality', DatasetModality.IMAGE.value)
        self.created_at: str = kwargs.get('created_at', datetime.utcnow().isoformat())

class CouchItem(CouchDBDocument):
    """Item document for CouchDB."""
    
    def __init__(self, **kwargs):
        super().__init__("item", **kwargs)
        self.dataset_id: str = kwargs.get('dataset_id', '')
        self.filename: str = kwargs.get('filename', '')
        self.path: str = kwargs.get('path', '')
        self.uploaded_at: str = kwargs.get('uploaded_at', datetime.utcnow().isoformat())
        self.embedding_vector: Optional[str] = kwargs.get('embedding_vector')
        self.proposed_label: Optional[str] = kwargs.get('proposed_label')
        self.proposed_confidence: Optional[float] = kwargs.get('proposed_confidence')
        self.labeled: bool = kwargs.get('labeled', False)

class CouchLabel(CouchDBDocument):
    """Label document for CouchDB."""
    
    def __init__(self, **kwargs):
        super().__init__("label", **kwargs)
        self.item_id: str = kwargs.get('item_id', '')
        self.dataset_id: str = kwargs.get('dataset_id', '')
        self.annotator_id: str = kwargs.get('annotator_id', '')
        self.label: str = kwargs.get('label', '')
        self.created_at: str = kwargs.get('created_at', datetime.utcnow().isoformat())

class CouchModelRun(CouchDBDocument):
    """Model run document for CouchDB."""
    
    def __init__(self, **kwargs):
        super().__init__("model_run", **kwargs)
        self.dataset_id: str = kwargs.get('dataset_id', '')
        self.model_name: str = kwargs.get('model_name', '')
        self.created_at: str = kwargs.get('created_at', datetime.utcnow().isoformat())
        self.params: Optional[str] = kwargs.get('params')

class CouchDBOperations:
    """CouchDB operations wrapper."""
    
    @staticmethod
    def save_document(doc: CouchDBDocument) -> str:
        """Save document to CouchDB and return document ID."""
        db = get_couchdb()
        if not db:
            raise Exception("CouchDB not available")
        
        doc_dict = doc.to_dict()
        if not doc._id:
            doc._id = str(uuid.uuid4())
            doc_dict['_id'] = doc._id
        
        doc_id, doc_rev = db.save(doc_dict)
        doc._rev = doc_rev
        return doc_id
    
    @staticmethod
    def get_document(doc_id: str, doc_class) -> Optional[CouchDBDocument]:
        """Get document by ID."""
        db = get_couchdb()
        if not db:
            return None
        
        try:
            doc_dict = db[doc_id]
            return doc_class.from_dict(doc_dict)
        except:
            return None
    
    @staticmethod
    def find_documents(doc_type: str, selector: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """Find documents by type and optional selector."""
        db = get_couchdb()
        if not db:
            return []
        
        # Create a view for document type if it doesn't exist
        view_name = f"by_{doc_type}"
        design_doc_id = f"_design/{doc_type}"
        
        try:
            # Try to get existing design document
            design_doc = db[design_doc_id]
        except:
            # Create design document with view
            design_doc = {
                "_id": design_doc_id,
                "views": {
                    view_name: {
                        "map": f"function(doc) {{ if(doc.doc_type == '{doc_type}') emit(doc._id, doc); }}"
                    }
                }
            }
            db.save(design_doc)
        
        # Query the view
        try:
            results = []
            for row in db.view(f"{doc_type}/{view_name}"):
                doc = row.value
                if selector:
                    # Simple selector matching
                    match = True
                    for key, value in selector.items():
                        if doc.get(key) != value:
                            match = False
                            break
                    if match:
                        results.append(doc)
                else:
                    results.append(doc)
            return results
        except Exception as e:
            print(f"Error querying view: {e}")
            return []
    
    @staticmethod
    def update_document(doc_id: str, updates: Dict[str, Any]) -> bool:
        """Update document with new values."""
        db = get_couchdb()
        if not db:
            return False
        
        try:
            doc = db[doc_id]
            doc.update(updates)
            db.save(doc)
            return True
        except:
            return False
    
    @staticmethod
    def delete_document(doc_id: str) -> bool:
        """Delete document by ID."""
        db = get_couchdb()
        if not db:
            return False
        
        try:
            doc = db[doc_id]
            db.delete(doc)
            return True
        except:
            return False