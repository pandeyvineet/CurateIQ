"""Test API endpoints."""

import pytest
import tempfile
import os
from PIL import Image
import io

def test_health_check(client):
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_login(client, test_user):
    """Test user login."""
    response = client.post(
        "/auth/login",
        data={"email": "test@example.com", "password": "testpass"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"

def test_login_invalid_credentials(client):
    """Test login with invalid credentials."""
    response = client.post(
        "/auth/login",
        data={"email": "invalid@example.com", "password": "wrongpass"}
    )
    assert response.status_code == 401

def test_create_dataset(client, auth_headers):
    """Test dataset creation."""
    response = client.post(
        "/datasets",
        json={"name": "Test Dataset", "modality": "image"},
        headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Test Dataset"
    assert data["modality"] == "image"

def test_list_datasets(client, auth_headers):
    """Test listing datasets."""
    # Create a dataset first
    client.post(
        "/datasets",
        json={"name": "Test Dataset", "modality": "image"},
        headers=auth_headers
    )
    
    response = client.get("/datasets", headers=auth_headers)
    assert response.status_code == 200
    datasets = response.json()
    assert len(datasets) == 1
    assert datasets[0]["name"] == "Test Dataset"

def create_test_image():
    """Create a test image file."""
    image = Image.new('RGB', (100, 100), color='red')
    img_bytes = io.BytesIO()
    image.save(img_bytes, format='PNG')
    img_bytes.seek(0)
    return img_bytes

def test_upload_files(client, auth_headers, temp_dir):
    """Test file upload."""
    # Create dataset
    dataset_response = client.post(
        "/datasets",
        json={"name": "Upload Test", "modality": "image"},
        headers=auth_headers
    )
    dataset_id = dataset_response.json()["id"]
    
    # Create test image
    test_image = create_test_image()
    
    # Upload file
    response = client.post(
        f"/datasets/{dataset_id}/upload",
        files={"files": ("test.png", test_image, "image/png")},
        headers=auth_headers
    )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data["files"]) == 1
    assert data["files"][0]["filename"] == "test.png"

def test_get_items(client, auth_headers):
    """Test getting dataset items."""
    # Create dataset
    dataset_response = client.post(
        "/datasets",
        json={"name": "Items Test", "modality": "image"},
        headers=auth_headers
    )
    dataset_id = dataset_response.json()["id"]
    
    # Upload a file first
    test_image = create_test_image()
    client.post(
        f"/datasets/{dataset_id}/upload",
        files={"files": ("test.png", test_image, "image/png")},
        headers=auth_headers
    )
    
    # Get items
    response = client.get(f"/datasets/{dataset_id}/items", headers=auth_headers)
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 1
    assert items[0]["filename"] == "test.png"

def test_label_item(client, auth_headers):
    """Test labeling an item."""
    # Create dataset and upload file
    dataset_response = client.post(
        "/datasets",
        json={"name": "Label Test", "modality": "image"},
        headers=auth_headers
    )
    dataset_id = dataset_response.json()["id"]
    
    test_image = create_test_image()
    upload_response = client.post(
        f"/datasets/{dataset_id}/upload",
        files={"files": ("test.png", test_image, "image/png")},
        headers=auth_headers
    )
    item_id = upload_response.json()["files"][0]["id"]
    
    # Label the item
    response = client.post(
        f"/datasets/{dataset_id}/items/{item_id}/label",
        json={"label": "test_label", "annotator_id": 1},
        headers=auth_headers
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["label"] == "test_label"

def test_get_metrics(client, auth_headers):
    """Test getting dataset metrics."""
    # Create dataset
    dataset_response = client.post(
        "/datasets",
        json={"name": "Metrics Test", "modality": "image"},
        headers=auth_headers
    )
    dataset_id = dataset_response.json()["id"]
    
    response = client.get(f"/datasets/{dataset_id}/metrics", headers=auth_headers)
    assert response.status_code == 200
    metrics = response.json()
    assert "total_items" in metrics
    assert "labeled_items" in metrics
    assert "label_distribution" in metrics

def test_export_csv(client, auth_headers):
    """Test CSV export."""
    # Create dataset and upload/label file
    dataset_response = client.post(
        "/datasets",
        json={"name": "Export Test", "modality": "image"},
        headers=auth_headers
    )
    dataset_id = dataset_response.json()["id"]
    
    test_image = create_test_image()
    upload_response = client.post(
        f"/datasets/{dataset_id}/upload",
        files={"files": ("test.png", test_image, "image/png")},
        headers=auth_headers
    )
    item_id = upload_response.json()["files"][0]["id"]
    
    # Label the item
    client.post(
        f"/datasets/{dataset_id}/items/{item_id}/label",
        json={"label": "test_label", "annotator_id": 1},
        headers=auth_headers
    )
    
    # Export as CSV
    response = client.get(
        f"/datasets/{dataset_id}/export",
        params={"format": "csv"},
        headers=auth_headers
    )
    
    assert response.status_code == 200
    csv_content = response.text
    assert "item_id" in csv_content
    assert "test_label" in csv_content

def test_export_coco(client, auth_headers):
    """Test COCO export."""
    # Create dataset and upload/label file
    dataset_response = client.post(
        "/datasets",
        json={"name": "COCO Export Test", "modality": "image"},
        headers=auth_headers
    )
    dataset_id = dataset_response.json()["id"]
    
    test_image = create_test_image()
    upload_response = client.post(
        f"/datasets/{dataset_id}/upload",
        files={"files": ("test.png", test_image, "image/png")},
        headers=auth_headers
    )
    item_id = upload_response.json()["files"][0]["id"]
    
    # Label the item
    client.post(
        f"/datasets/{dataset_id}/items/{item_id}/label",
        json={"label": "test_label", "annotator_id": 1},
        headers=auth_headers
    )
    
    # Export as COCO
    response = client.get(
        f"/datasets/{dataset_id}/export",
        params={"format": "coco"},
        headers=auth_headers
    )
    
    assert response.status_code == 200
    coco_data = response.json()
    assert "images" in coco_data
    assert "annotations" in coco_data
    assert "categories" in coco_data
    assert len(coco_data["images"]) == 1
    assert len(coco_data["annotations"]) == 1