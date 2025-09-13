"""SQLModel database models."""

from datetime import datetime
from typing import Optional, List
from sqlmodel import SQLModel, Field, Relationship
from enum import Enum

class UserRole(str, Enum):
    """User roles for authorization."""
    ANNOTATOR = "annotator"
    ADMIN = "admin"

class DatasetModality(str, Enum):
    """Supported data modalities."""
    IMAGE = "image"
    TEXT = "text"

class ExportFormat(str, Enum):
    """Supported export formats."""
    COCO = "coco"
    CSV = "csv"

# Database Models
class User(SQLModel, table=True):
    """User model for authentication and authorization."""
    __tablename__ = "users"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True)
    hashed_password: str
    role: UserRole = Field(default=UserRole.ANNOTATOR)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Relationships
    labels: List["Label"] = Relationship(back_populates="annotator")

class Dataset(SQLModel, table=True):
    """Dataset model for organizing data collections."""
    __tablename__ = "datasets"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    modality: DatasetModality
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Relationships
    items: List["Item"] = Relationship(back_populates="dataset")
    labels: List["Label"] = Relationship(back_populates="dataset")
    model_runs: List["ModelRun"] = Relationship(back_populates="dataset")

class Item(SQLModel, table=True):
    """Individual data item (image, text, etc.)."""
    __tablename__ = "items"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    dataset_id: int = Field(foreign_key="datasets.id", index=True)
    filename: str
    path: str
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)
    
    # ML-related fields
    embedding_vector: Optional[str] = None  # JSON-serialized vector
    proposed_label: Optional[str] = None
    proposed_confidence: Optional[float] = None
    labeled: bool = Field(default=False)
    
    # Relationships
    dataset: Dataset = Relationship(back_populates="items")
    labels: List["Label"] = Relationship(back_populates="item")

class Label(SQLModel, table=True):
    """Human annotations for data items."""
    __tablename__ = "labels"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    item_id: int = Field(foreign_key="items.id", index=True)
    dataset_id: int = Field(foreign_key="datasets.id", index=True)
    annotator_id: int = Field(foreign_key="users.id", index=True)
    label: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Relationships
    item: Item = Relationship(back_populates="labels")
    dataset: Dataset = Relationship(back_populates="labels")
    annotator: User = Relationship(back_populates="labels")

class ModelRun(SQLModel, table=True):
    """Track model inference runs for auditing."""
    __tablename__ = "model_runs"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    dataset_id: int = Field(foreign_key="datasets.id", index=True)
    model_name: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    params: Optional[str] = None  # JSON-serialized parameters
    
    # Relationships
    dataset: Dataset = Relationship(back_populates="model_runs")

# Pydantic Models for API
class DatasetCreate(SQLModel):
    """Request model for creating datasets."""
    name: str
    modality: DatasetModality = DatasetModality.IMAGE

class DatasetResponse(SQLModel):
    """Response model for dataset information."""
    id: int
    name: str
    modality: DatasetModality
    created_at: datetime
    item_count: int = 0
    labeled_count: int = 0

class ItemResponse(SQLModel):
    """Response model for data items."""
    id: int
    dataset_id: int
    filename: str
    uploaded_at: datetime
    proposed_label: Optional[str] = None
    proposed_confidence: Optional[float] = None
    labeled: bool
    human_label: Optional[str] = None

class LabelCreate(SQLModel):
    """Request model for creating labels."""
    label: str
    annotator_id: int

class UserCreate(SQLModel):
    """Request model for creating users."""
    email: str
    password: str
    role: UserRole = UserRole.ANNOTATOR

class UserResponse(SQLModel):
    """Response model for user information."""
    id: int
    email: str
    role: UserRole
    created_at: datetime

class Token(SQLModel):
    """JWT token response."""
    access_token: str
    token_type: str

class DatasetMetrics(SQLModel):
    """Dataset statistics and metrics."""
    total_items: int
    labeled_items: int
    label_distribution: dict
    avg_confidence: Optional[float]
    drift_detected: bool = False