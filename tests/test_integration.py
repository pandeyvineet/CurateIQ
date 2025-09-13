"""Integration tests covering full workflows."""

import pytest
import tempfile
import os
from PIL import Image
import io

def create_test_images(count=10):
    """Create multiple test images."""
    images = []
    for i in range(count):
        image = Image.new('RGB', (100, 100), color=(i*25 % 255, 100, 150))
        img_bytes = io.BytesIO()
        image.save(img_bytes, format='PNG')
        img_bytes.seek(0)
        images.append((f"test_{i}.png", img_bytes))
    return images

def test_full_workflow(client, auth_headers):
    """Test complete workflow: create dataset, upload, auto-label, annotate, export."""
    
    # 1. Create dataset
    dataset_response = client.post(
        "/datasets",
        json={"name": "Integration Test Dataset", "modality": "image"},
        headers=auth_headers
    )
    assert dataset_response.status_code == 200
    dataset_id = dataset_response.json()["id"]
    
    # 2. Upload multiple images
    test_images = create_test_images(10)
    files = []
    for filename, img_bytes in test_images:
        files.append(("files", (filename, img_bytes, "image/png")))
    
    upload_response = client.post(
        f"/datasets/{dataset_id}/upload",
        files=files,
        headers=auth_headers
    )
    assert upload_response.status_code == 200
    upload_data = upload_response.json()
    assert len(upload_data["files"]) == 10
    
    # 3. Verify items were created
    items_response = client.get(f"/datasets/{dataset_id}/items", headers=auth_headers)
    assert items_response.status_code == 200
    items = items_response.json()
    assert len(items) == 10
    
    # 4. Trigger auto-labeling
    auto_label_response = client.post(
        f"/datasets/{dataset_id}/auto_label",
        headers=auth_headers
    )
    assert auto_label_response.status_code == 200
    assert "task_id" in auto_label_response.json()
    
    # 5. Manually label some items
    for i, item in enumerate(items[:3]):  # Label first 3 items
        label_response = client.post(
            f"/datasets/{dataset_id}/items/{item['id']}/label",
            json={"label": f"manual_label_{i}", "annotator_id": 1},
            headers=auth_headers
        )
        assert label_response.status_code == 200
    
    # 6. Check metrics
    metrics_response = client.get(f"/datasets/{dataset_id}/metrics", headers=auth_headers)
    assert metrics_response.status_code == 200
    metrics = metrics_response.json()
    assert metrics["total_items"] == 10
    assert metrics["labeled_items"] == 3  # We labeled 3 items
    
    # 7. Export as CSV
    csv_response = client.get(
        f"/datasets/{dataset_id}/export",
        params={"format": "csv"},
        headers=auth_headers
    )
    assert csv_response.status_code == 200
    csv_content = csv_response.text
    assert "manual_label_0" in csv_content
    
    # 8. Export as COCO
    coco_response = client.get(
        f"/datasets/{dataset_id}/export",
        params={"format": "coco"},
        headers=auth_headers
    )
    assert coco_response.status_code == 200
    coco_data = coco_response.json()
    
    # Verify COCO structure
    assert "images" in coco_data
    assert "annotations" in coco_data
    assert "categories" in coco_data
    assert len(coco_data["images"]) == 3  # Only labeled items
    assert len(coco_data["annotations"]) == 3

def test_dataset_lifecycle(client, auth_headers):
    """Test dataset creation, population, and management."""
    
    # Create multiple datasets
    datasets = []
    for i in range(3):
        response = client.post(
            "/datasets",
            json={"name": f"Dataset {i}", "modality": "image"},
            headers=auth_headers
        )
        assert response.status_code == 200
        datasets.append(response.json())
    
    # List all datasets
    list_response = client.get("/datasets", headers=auth_headers)
    assert list_response.status_code == 200
    all_datasets = list_response.json()
    assert len(all_datasets) == 3
    
    # Add items to each dataset
    for dataset in datasets:
        test_image = io.BytesIO()
        Image.new('RGB', (100, 100), color='blue').save(test_image, format='PNG')
        test_image.seek(0)
        
        upload_response = client.post(
            f"/datasets/{dataset['id']}/upload",
            files={"files": ("test.png", test_image, "image/png")},
            headers=auth_headers
        )
        assert upload_response.status_code == 200
    
    # Verify each dataset has items
    for dataset in datasets:
        items_response = client.get(f"/datasets/{dataset['id']}/items", headers=auth_headers)
        assert items_response.status_code == 200
        items = items_response.json()
        assert len(items) == 1

def test_annotation_workflow(client, auth_headers):
    """Test human annotation workflow."""
    
    # Create dataset and upload images
    dataset_response = client.post(
        "/datasets",
        json={"name": "Annotation Test", "modality": "image"},
        headers=auth_headers
    )
    dataset_id = dataset_response.json()["id"]
    
    # Upload test images
    test_images = create_test_images(5)
    files = []
    for filename, img_bytes in test_images:
        files.append(("files", (filename, img_bytes, "image/png")))
    
    upload_response = client.post(
        f"/datasets/{dataset_id}/upload",
        files=files,
        headers=auth_headers
    )
    assert upload_response.status_code == 200
    
    # Get items
    items_response = client.get(f"/datasets/{dataset_id}/items", headers=auth_headers)
    items = items_response.json()
    
    # Annotate items with different labels
    labels = ["cat", "dog", "bird", "cat", "dog"]
    for item, label in zip(items, labels):
        label_response = client.post(
            f"/datasets/{dataset_id}/items/{item['id']}/label",
            json={"label": label, "annotator_id": 1},
            headers=auth_headers
        )
        assert label_response.status_code == 200
    
    # Check label distribution in metrics
    metrics_response = client.get(f"/datasets/{dataset_id}/metrics", headers=auth_headers)
    metrics = metrics_response.json()
    
    label_dist = metrics["label_distribution"]
    assert label_dist["cat"] == 2
    assert label_dist["dog"] == 2
    assert label_dist["bird"] == 1
    assert metrics["labeled_items"] == 5

def test_error_handling(client, auth_headers):
    """Test error handling for various scenarios."""
    
    # Try to access non-existent dataset
    response = client.get("/datasets/99999", headers=auth_headers)
    assert response.status_code == 404
    
    # Try to upload to non-existent dataset
    test_image = io.BytesIO()
    Image.new('RGB', (100, 100), color='red').save(test_image, format='PNG')
    test_image.seek(0)
    
    response = client.post(
        "/datasets/99999/upload",
        files={"files": ("test.png", test_image, "image/png")},
        headers=auth_headers
    )
    assert response.status_code == 404
    
    # Try to label non-existent item
    response = client.post(
        "/datasets/1/items/99999/label",
        json={"label": "test", "annotator_id": 1},
        headers=auth_headers
    )
    assert response.status_code == 404
    
    # Try to access endpoints without authentication
    response = client.get("/datasets")
    assert response.status_code == 401