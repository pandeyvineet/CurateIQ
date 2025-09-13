"""FastAPI main application."""

import os
import shutil
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import HTTPBearer
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session
import io
import json

from app.config import settings
from app.database import get_session, create_db_and_tables
from app.models import (
    Dataset, Item, Label, User,
    DatasetCreate, DatasetResponse, ItemResponse, LabelCreate, 
    UserCreate, UserResponse, Token, DatasetMetrics, ExportFormat
)
from app.crud import DatasetCRUD, ItemCRUD, LabelCRUD, UserCRUD
from app.auth import authenticate_user, create_access_token, get_current_user, require_admin
from app.tasks import auto_label_dataset, generate_embeddings, find_duplicates
from app.export import export_dataset

# Create FastAPI app
app = FastAPI(
    title="Data Curator API",
    description="Autonomous Data Curator for ML Teams - Image MVP",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # TODO: Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security
security = HTTPBearer()

@app.on_event("startup")
async def startup_event():
    """Initialize database on startup."""
    create_db_and_tables()

# Health check
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "data-curator-api"}

# Authentication endpoints
@app.post("/auth/login", response_model=Token)
async def login(
    email: str = Form(...),
    password: str = Form(...),
    session: Session = Depends(get_session)
):
    """Authenticate user and return JWT token."""
    user = authenticate_user(session, email, password)
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password"
        )
    
    access_token = create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}

@app.post("/auth/register", response_model=UserResponse)
async def register(
    user: UserCreate,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_admin)  # Only admins can create users
):
    """Register a new user."""
    # Check if user already exists
    existing_user = UserCRUD.get_by_email(session, user.email)
    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )
    
    db_user = UserCRUD.create(session, user)
    return UserResponse(
        id=db_user.id,
        email=db_user.email,
        role=db_user.role,
        created_at=db_user.created_at
    )

# Dataset endpoints
@app.post("/datasets", response_model=DatasetResponse)
async def create_dataset(
    dataset: DatasetCreate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """Create a new dataset."""
    db_dataset = DatasetCRUD.create(session, dataset)
    return DatasetResponse(
        id=db_dataset.id,
        name=db_dataset.name,
        modality=db_dataset.modality,
        created_at=db_dataset.created_at
    )

@app.get("/datasets", response_model=List[DatasetResponse])
async def list_datasets(
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """List all datasets."""
    return DatasetCRUD.get_all(session)

@app.get("/datasets/{dataset_id}", response_model=DatasetResponse)
async def get_dataset(
    dataset_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """Get dataset by ID."""
    dataset = DatasetCRUD.get(session, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    datasets = DatasetCRUD.get_all(session)
    for ds in datasets:
        if ds.id == dataset_id:
            return ds
    
    raise HTTPException(status_code=404, detail="Dataset not found")

@app.post("/datasets/{dataset_id}/upload")
async def upload_files(
    dataset_id: int,
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """Upload files to a dataset."""
    dataset = DatasetCRUD.get(session, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    # Create dataset directory
    dataset_dir = os.path.join(settings.DATA_PATH, f"dataset_{dataset_id}")
    os.makedirs(dataset_dir, exist_ok=True)
    
    uploaded_files = []
    
    for file in files:
        # Validate file extension
        file_ext = os.path.splitext(file.filename)[1].lower()
        if file_ext not in settings.ALLOWED_EXTENSIONS:
            continue
        
        # Save file
        file_path = os.path.join(dataset_dir, file.filename)
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Create database record
        db_item = ItemCRUD.create(
            session=session,
            dataset_id=dataset_id,
            filename=file.filename,
            path=file_path
        )
        
        uploaded_files.append({
            "id": db_item.id,
            "filename": file.filename,
            "size": os.path.getsize(file_path)
        })
    
    # Trigger background processing
    if uploaded_files:
        background_tasks.add_task(
            lambda: auto_label_dataset.delay(dataset_id)
        )
        background_tasks.add_task(
            lambda: generate_embeddings.delay(dataset_id)
        )
    
    return {
        "message": f"Uploaded {len(uploaded_files)} files",
        "files": uploaded_files
    }

@app.post("/datasets/{dataset_id}/auto_label")
async def trigger_auto_label(
    dataset_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """Trigger auto-labeling for a dataset."""
    dataset = DatasetCRUD.get(session, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    task = auto_label_dataset.delay(dataset_id)
    return {"task_id": task.id, "status": "started"}

@app.get("/datasets/{dataset_id}/items", response_model=List[ItemResponse])
async def list_items(
    dataset_id: int,
    skip: int = 0,
    limit: int = 100,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """List items in a dataset with pagination."""
    dataset = DatasetCRUD.get(session, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    return ItemCRUD.get_by_dataset(session, dataset_id, skip, limit)

@app.post("/datasets/{dataset_id}/items/{item_id}/label")
async def label_item(
    dataset_id: int,
    item_id: int,
    label_data: LabelCreate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """Add or edit label for an item."""
    # Verify item belongs to dataset
    item = ItemCRUD.get(session, item_id)
    if not item or item.dataset_id != dataset_id:
        raise HTTPException(status_code=404, detail="Item not found")
    
    # Set annotator_id to current user
    label_data.annotator_id = current_user.id
    
    db_label = LabelCRUD.create(session, item_id, label_data)
    return {
        "id": db_label.id,
        "label": db_label.label,
        "created_at": db_label.created_at
    }

@app.get("/datasets/{dataset_id}/export")
async def export_dataset_endpoint(
    dataset_id: int,
    format: ExportFormat,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """Export dataset in specified format."""
    dataset = DatasetCRUD.get(session, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    try:
        exported_data = export_dataset(session, dataset_id, format.value)
        
        if format == ExportFormat.COCO:
            # Return JSON response
            return JSONResponse(content=exported_data)
        elif format == ExportFormat.CSV:
            # Return CSV file
            return StreamingResponse(
                io.StringIO(exported_data),
                media_type="text/csv",
                headers={"Content-Disposition": f"attachment; filename=dataset_{dataset_id}.csv"}
            )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/datasets/{dataset_id}/metrics", response_model=DatasetMetrics)
async def get_dataset_metrics(
    dataset_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """Get dataset statistics and metrics."""
    dataset = DatasetCRUD.get(session, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    return DatasetCRUD.get_metrics(session, dataset_id)

@app.post("/datasets/{dataset_id}/find_duplicates")
async def find_dataset_duplicates(
    dataset_id: int,
    threshold: float = 0.95,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """Find potential duplicates in a dataset."""
    dataset = DatasetCRUD.get(session, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    task = find_duplicates.delay(dataset_id, threshold)
    return {"task_id": task.id, "status": "started"}

# Task status endpoint
@app.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    """Get status of a background task."""
    from app.tasks import celery_app
    
    task = celery_app.AsyncResult(task_id)
    
    if task.state == "PENDING":
        response = {
            "task_id": task_id,
            "state": task.state,
            "status": "Task is waiting to be processed"
        }
    elif task.state == "PROGRESS":
        response = {
            "task_id": task_id,
            "state": task.state,
            "current": task.info.get("current", 0),
            "total": task.info.get("total", 1),
            "status": f"Processing item {task.info.get('current', 0)} of {task.info.get('total', 1)}"
        }
    elif task.state == "SUCCESS":
        response = {
            "task_id": task_id,
            "state": task.state,
            "result": task.result
        }
    else:  # FAILURE
        response = {
            "task_id": task_id,
            "state": task.state,
            "error": str(task.info)
        }
    
    return response

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)