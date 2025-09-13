"""Machine learning utilities for auto-labeling and embeddings."""

import json
import os
import numpy as np
import faiss
from typing import List, Tuple, Optional, Dict
from PIL import Image
import torch
import torch.nn.functional as F
from torchvision import transforms, models

from app.config import settings

class ImageClassifier:
    """Pretrained ResNet18 classifier for auto-labeling."""
    
    def __init__(self):
        self.model = models.resnet18(pretrained=True)
        self.model.eval()
        
        # ImageNet preprocessing
        self.transform = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], 
                               std=[0.229, 0.224, 0.225])
        ])
        
        # Load ImageNet class names
        self.class_names = self._load_imagenet_classes()
    
    def _load_imagenet_classes(self) -> List[str]:
        """Load ImageNet class names."""
        # Simplified class names for demo - in production, load from file
        return [
            "airplane", "automobile", "bird", "cat", "deer",
            "dog", "frog", "horse", "ship", "truck",
            "person", "bicycle", "motorcycle", "bus", "train",
            "bottle", "chair", "couch", "table", "monitor"
        ]
    
    def predict(self, image_path: str) -> Tuple[str, float]:
        """Predict label and confidence for an image."""
        try:
            # Load and preprocess image
            image = Image.open(image_path).convert('RGB')
            input_tensor = self.transform(image).unsqueeze(0)
            
            # Get predictions
            with torch.no_grad():
                outputs = self.model(input_tensor)
                probabilities = F.softmax(outputs, dim=1)
                confidence, predicted_idx = torch.max(probabilities, 1)
            
            # Map to simplified class names (use modulo for demo)
            class_idx = predicted_idx.item() % len(self.class_names)
            predicted_label = self.class_names[class_idx]
            confidence_score = confidence.item()
            
            return predicted_label, confidence_score
            
        except Exception as e:
            print(f"Error predicting image {image_path}: {e}")
            return "unknown", 0.0

class EmbeddingExtractor:
    """Extract embeddings from images using ResNet18 features."""
    
    def __init__(self):
        # Load ResNet18 and remove the final classification layer
        self.model = models.resnet18(pretrained=True)
        self.model = torch.nn.Sequential(*list(self.model.children())[:-1])
        self.model.eval()
        
        self.transform = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], 
                               std=[0.229, 0.224, 0.225])
        ])
    
    def extract(self, image_path: str) -> Optional[np.ndarray]:
        """Extract embedding vector from an image."""
        try:
            image = Image.open(image_path).convert('RGB')
            input_tensor = self.transform(image).unsqueeze(0)
            
            with torch.no_grad():
                embedding = self.model(input_tensor)
                # Flatten to 1D vector
                embedding = embedding.view(embedding.size(0), -1)
                return embedding.numpy().flatten()
                
        except Exception as e:
            print(f"Error extracting embedding from {image_path}: {e}")
            return None

# Vector database functionality moved to app/vector_db.py
# This is kept for backward compatibility
from app.vector_db import get_vector_database, FAISSVectorDB as FAISSIndex

# Global instances (initialized lazily)
_classifier = None
_extractor = None

def get_classifier() -> ImageClassifier:
    """Get global classifier instance."""
    global _classifier
    if _classifier is None:
        _classifier = ImageClassifier()
    return _classifier

def get_extractor() -> EmbeddingExtractor:
    """Get global embedding extractor instance."""
    global _extractor
    if _extractor is None:
        _extractor = EmbeddingExtractor()
    return _extractor