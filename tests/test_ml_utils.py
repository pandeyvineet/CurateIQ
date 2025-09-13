"""Test ML utilities."""

import pytest
import numpy as np
import tempfile
import os
from PIL import Image

from app.ml_utils import ImageClassifier, EmbeddingExtractor, FAISSIndex

def create_test_image(filepath):
    """Create a test image file."""
    image = Image.new('RGB', (224, 224), color='red')
    image.save(filepath)

def test_image_classifier():
    """Test image classification."""
    classifier = ImageClassifier()
    
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
        create_test_image(tmp.name)
        
        try:
            label, confidence = classifier.predict(tmp.name)
            assert isinstance(label, str)
            assert isinstance(confidence, float)
            assert 0.0 <= confidence <= 1.0
        finally:
            os.unlink(tmp.name)

def test_embedding_extractor():
    """Test embedding extraction."""
    extractor = EmbeddingExtractor()
    
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
        create_test_image(tmp.name)
        
        try:
            embedding = extractor.extract(tmp.name)
            assert embedding is not None
            assert isinstance(embedding, np.ndarray)
            assert len(embedding.shape) == 1  # 1D vector
            assert embedding.shape[0] == 512  # ResNet18 feature size
        finally:
            os.unlink(tmp.name)

def test_faiss_index():
    """Test FAISS indexing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Mock settings for test
        import app.ml_utils
        original_path = app.ml_utils.settings.FAISS_INDEX_PATH
        app.ml_utils.settings.FAISS_INDEX_PATH = tmpdir
        
        try:
            index = FAISSIndex(dataset_id=1)
            
            # Create test embeddings
            embedding1 = np.random.rand(512).astype(np.float32)
            embedding2 = np.random.rand(512).astype(np.float32)
            
            # Add embeddings
            index.add_embedding(1, embedding1)
            index.add_embedding(2, embedding2)
            
            # Test similarity search
            similar = index.find_similar(embedding1, k=2)
            assert len(similar) == 2
            assert similar[0][0] == 1  # Should find itself first
            assert similar[0][1] > 0.9  # High similarity to itself
            
        finally:
            app.ml_utils.settings.FAISS_INDEX_PATH = original_path

def test_faiss_duplicate_detection():
    """Test duplicate detection."""
    with tempfile.TemporaryDirectory() as tmpdir:
        import app.ml_utils
        original_path = app.ml_utils.settings.FAISS_INDEX_PATH
        app.ml_utils.settings.FAISS_INDEX_PATH = tmpdir
        
        try:
            index = FAISSIndex(dataset_id=2)
            
            # Create similar embeddings (duplicates)
            base_embedding = np.random.rand(512).astype(np.float32)
            duplicate1 = base_embedding + np.random.rand(512) * 0.01  # Very similar
            duplicate2 = base_embedding + np.random.rand(512) * 0.01  # Very similar
            different = np.random.rand(512).astype(np.float32)  # Different
            
            # Add embeddings
            index.add_embedding(1, base_embedding)
            index.add_embedding(2, duplicate1)
            index.add_embedding(3, duplicate2)
            index.add_embedding(4, different)
            
            # Find duplicates with high threshold
            duplicates = index.find_duplicates(threshold=0.8)
            
            # Should find at least one cluster of duplicates
            assert len(duplicates) >= 1
            
        finally:
            app.ml_utils.settings.FAISS_INDEX_PATH = original_path