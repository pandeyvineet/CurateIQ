"""Vector database abstraction layer supporting FAISS, pgvector, and Chroma."""

import json
import os
import numpy as np
from typing import List, Tuple, Optional, Dict, Any, Union
from abc import ABC, abstractmethod
import uuid

from app.config import settings, VectorDatabaseType

class VectorDatabase(ABC):
    """Abstract base class for vector databases."""
    
    @abstractmethod
    def add_embedding(self, item_id: Union[str, int], embedding: np.ndarray, metadata: Optional[Dict] = None):
        """Add an embedding to the database."""
        pass
    
    @abstractmethod
    def find_similar(self, embedding: np.ndarray, k: int = 5) -> List[Tuple[Union[str, int], float]]:
        """Find k most similar items."""
        pass
    
    @abstractmethod
    def find_duplicates(self, threshold: float = 0.95) -> List[List[Union[str, int]]]:
        """Find potential duplicate clusters."""
        pass
    
    @abstractmethod
    def delete_embedding(self, item_id: Union[str, int]) -> bool:
        """Delete an embedding by item ID."""
        pass
    
    @abstractmethod
    def get_embedding(self, item_id: Union[str, int]) -> Optional[np.ndarray]:
        """Get embedding by item ID."""
        pass

class FAISSVectorDB(VectorDatabase):
    """FAISS-based vector database implementation."""
    
    def __init__(self, dataset_id: Union[str, int]):
        import faiss
        
        self.dataset_id = str(dataset_id)
        self.index_path = os.path.join(
            settings.FAISS_INDEX_PATH, 
            f"dataset_{dataset_id}.index"
        )
        self.metadata_path = os.path.join(
            settings.FAISS_INDEX_PATH, 
            f"dataset_{dataset_id}_metadata.json"
        )
        
        self.index = None
        self.item_ids = []
        self.metadata = {}
        self.load_index()
    
    def load_index(self):
        """Load existing FAISS index or create new one."""
        import faiss
        
        if os.path.exists(self.index_path) and os.path.exists(self.metadata_path):
            try:
                self.index = faiss.read_index(self.index_path)
                with open(self.metadata_path, 'r') as f:
                    data = json.load(f)
                    self.item_ids = data.get('item_ids', [])
                    self.metadata = data.get('metadata', {})
                print(f"Loaded FAISS index for dataset {self.dataset_id}")
            except Exception as e:
                print(f"Error loading FAISS index: {e}")
                self._create_new_index()
        else:
            self._create_new_index()
    
    def _create_new_index(self):
        """Create a new FAISS index."""
        import faiss
        self.index = faiss.IndexFlatIP(settings.EMBEDDING_DIM)
        self.item_ids = []
        self.metadata = {}
    
    def add_embedding(self, item_id: Union[str, int], embedding: np.ndarray, metadata: Optional[Dict] = None):
        """Add an embedding to the index."""
        if embedding.shape[0] != settings.EMBEDDING_DIM:
            print(f"Warning: Embedding dimension mismatch. Expected {settings.EMBEDDING_DIM}, got {embedding.shape[0]}")
            return
        
        # Normalize for cosine similarity
        embedding = embedding / np.linalg.norm(embedding)
        embedding = embedding.reshape(1, -1).astype(np.float32)
        
        self.index.add(embedding)
        self.item_ids.append(str(item_id))
        if metadata:
            self.metadata[str(item_id)] = metadata
        self.save_index()
    
    def find_similar(self, embedding: np.ndarray, k: int = 5) -> List[Tuple[str, float]]:
        """Find k most similar items."""
        if self.index.ntotal == 0:
            return []
        
        # Normalize query embedding
        embedding = embedding / np.linalg.norm(embedding)
        embedding = embedding.reshape(1, -1).astype(np.float32)
        
        # Search
        similarities, indices = self.index.search(embedding, min(k, self.index.ntotal))
        
        results = []
        for similarity, idx in zip(similarities[0], indices[0]):
            if idx != -1 and idx < len(self.item_ids):
                results.append((self.item_ids[idx], float(similarity)))
        
        return results
    
    def find_duplicates(self, threshold: float = 0.95) -> List[List[str]]:
        """Find potential duplicate clusters."""
        if self.index.ntotal < 2:
            return []
        
        duplicates = []
        processed = set()
        
        for i in range(self.index.ntotal):
            if i in processed:
                continue
            
            # Get embedding for item i
            embedding = self.index.reconstruct(i).reshape(1, -1)
            
            # Find similar items
            similarities, indices = self.index.search(embedding, self.index.ntotal)
            
            cluster = []
            for similarity, idx in zip(similarities[0], indices[0]):
                if similarity >= threshold and idx not in processed:
                    cluster.append(self.item_ids[idx])
                    processed.add(idx)
            
            if len(cluster) > 1:
                duplicates.append(cluster)
        
        return duplicates
    
    def delete_embedding(self, item_id: Union[str, int]) -> bool:
        """Delete an embedding by item ID (FAISS doesn't support deletion, rebuild required)."""
        # FAISS doesn't support deletion, would need to rebuild index
        return False
    
    def get_embedding(self, item_id: Union[str, int]) -> Optional[np.ndarray]:
        """Get embedding by item ID."""
        try:
            idx = self.item_ids.index(str(item_id))
            return self.index.reconstruct(idx)
        except (ValueError, IndexError):
            return None
    
    def save_index(self):
        """Save FAISS index and metadata to disk."""
        import faiss
        try:
            faiss.write_index(self.index, self.index_path)
            with open(self.metadata_path, 'w') as f:
                json.dump({
                    'item_ids': self.item_ids,
                    'metadata': self.metadata
                }, f)
        except Exception as e:
            print(f"Error saving FAISS index: {e}")

class PgVectorDB(VectorDatabase):
    """pgvector-based vector database implementation."""
    
    def __init__(self, dataset_id: Union[str, int]):
        import psycopg2
        from psycopg2.extras import RealDictCursor
        
        self.dataset_id = str(dataset_id)
        self.connection = psycopg2.connect(settings.PGVECTOR_URL)
        self.connection.autocommit = True
        
        # Create table and enable pgvector extension
        self._setup_database()
    
    def _setup_database(self):
        """Setup pgvector database and tables."""
        with self.connection.cursor() as cursor:
            # Enable pgvector extension
            cursor.execute("CREATE EXTENSION IF NOT EXISTS vector;")
            
            # Create embeddings table
            cursor.execute(f"""
                CREATE TABLE IF NOT EXISTS embeddings_{self.dataset_id} (
                    item_id TEXT PRIMARY KEY,
                    embedding vector({settings.EMBEDDING_DIM}),
                    metadata JSONB,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            
            # Create index for similarity search
            cursor.execute(f"""
                CREATE INDEX IF NOT EXISTS embeddings_{self.dataset_id}_embedding_idx 
                ON embeddings_{self.dataset_id} 
                USING ivfflat (embedding vector_cosine_ops) 
                WITH (lists = 100);
            """)
    
    def add_embedding(self, item_id: Union[str, int], embedding: np.ndarray, metadata: Optional[Dict] = None):
        """Add an embedding to the database."""
        with self.connection.cursor() as cursor:
            # Convert numpy array to list for pgvector
            embedding_list = embedding.tolist()
            
            cursor.execute(f"""
                INSERT INTO embeddings_{self.dataset_id} (item_id, embedding, metadata)
                VALUES (%s, %s, %s)
                ON CONFLICT (item_id) DO UPDATE SET
                    embedding = EXCLUDED.embedding,
                    metadata = EXCLUDED.metadata;
            """, (str(item_id), embedding_list, json.dumps(metadata) if metadata else None))
    
    def find_similar(self, embedding: np.ndarray, k: int = 5) -> List[Tuple[str, float]]:
        """Find k most similar items using cosine similarity."""
        with self.connection.cursor() as cursor:
            embedding_list = embedding.tolist()
            
            cursor.execute(f"""
                SELECT item_id, 1 - (embedding <=> %s) as similarity
                FROM embeddings_{self.dataset_id}
                ORDER BY embedding <=> %s
                LIMIT %s;
            """, (embedding_list, embedding_list, k))
            
            return [(row[0], float(row[1])) for row in cursor.fetchall()]
    
    def find_duplicates(self, threshold: float = 0.95) -> List[List[str]]:
        """Find potential duplicate clusters."""
        with self.connection.cursor() as cursor:
            cursor.execute(f"""
                SELECT a.item_id, b.item_id, 1 - (a.embedding <=> b.embedding) as similarity
                FROM embeddings_{self.dataset_id} a
                JOIN embeddings_{self.dataset_id} b ON a.item_id < b.item_id
                WHERE 1 - (a.embedding <=> b.embedding) >= %s
                ORDER BY similarity DESC;
            """, (threshold,))
            
            # Group similar items into clusters
            edges = cursor.fetchall()
            clusters = []
            processed = set()
            
            for item1, item2, similarity in edges:
                if item1 not in processed and item2 not in processed:
                    clusters.append([item1, item2])
                    processed.add(item1)
                    processed.add(item2)
            
            return clusters
    
    def delete_embedding(self, item_id: Union[str, int]) -> bool:
        """Delete an embedding by item ID."""
        with self.connection.cursor() as cursor:
            cursor.execute(f"""
                DELETE FROM embeddings_{self.dataset_id} WHERE item_id = %s;
            """, (str(item_id),))
            return cursor.rowcount > 0
    
    def get_embedding(self, item_id: Union[str, int]) -> Optional[np.ndarray]:
        """Get embedding by item ID."""
        with self.connection.cursor() as cursor:
            cursor.execute(f"""
                SELECT embedding FROM embeddings_{self.dataset_id} WHERE item_id = %s;
            """, (str(item_id),))
            
            result = cursor.fetchone()
            if result:
                return np.array(result[0])
            return None

class ChromaVectorDB(VectorDatabase):
    """Chroma-based vector database implementation."""
    
    def __init__(self, dataset_id: Union[str, int]):
        import chromadb
        
        self.dataset_id = str(dataset_id)
        self.client = chromadb.HttpClient(
            host=settings.CHROMA_HOST,
            port=settings.CHROMA_PORT
        )
        
        # Get or create collection
        collection_name = f"{settings.CHROMA_COLLECTION}_{dataset_id}"
        try:
            self.collection = self.client.get_collection(collection_name)
        except:
            self.collection = self.client.create_collection(
                name=collection_name,
                metadata={"dataset_id": str(dataset_id)}
            )
    
    def add_embedding(self, item_id: Union[str, int], embedding: np.ndarray, metadata: Optional[Dict] = None):
        """Add an embedding to Chroma."""
        self.collection.add(
            embeddings=[embedding.tolist()],
            ids=[str(item_id)],
            metadatas=[metadata] if metadata else None
        )
    
    def find_similar(self, embedding: np.ndarray, k: int = 5) -> List[Tuple[str, float]]:
        """Find k most similar items."""
        results = self.collection.query(
            query_embeddings=[embedding.tolist()],
            n_results=k
        )
        
        similar_items = []
        if results['ids'] and results['distances']:
            for item_id, distance in zip(results['ids'][0], results['distances'][0]):
                # Convert distance to similarity (Chroma returns L2 distance)
                similarity = 1.0 / (1.0 + distance)
                similar_items.append((item_id, similarity))
        
        return similar_items
    
    def find_duplicates(self, threshold: float = 0.95) -> List[List[str]]:
        """Find potential duplicate clusters."""
        # Get all embeddings
        all_results = self.collection.get(include=['embeddings'])
        
        if not all_results['ids'] or not all_results['embeddings']:
            return []
        
        duplicates = []
        processed = set()
        
        for i, (item_id, embedding) in enumerate(zip(all_results['ids'], all_results['embeddings'])):
            if item_id in processed:
                continue
            
            # Find similar items for this embedding
            similar = self.find_similar(np.array(embedding), k=len(all_results['ids']))
            
            cluster = []
            for similar_id, similarity in similar:
                if similarity >= threshold and similar_id not in processed:
                    cluster.append(similar_id)
                    processed.add(similar_id)
            
            if len(cluster) > 1:
                duplicates.append(cluster)
        
        return duplicates
    
    def delete_embedding(self, item_id: Union[str, int]) -> bool:
        """Delete an embedding by item ID."""
        try:
            self.collection.delete(ids=[str(item_id)])
            return True
        except:
            return False
    
    def get_embedding(self, item_id: Union[str, int]) -> Optional[np.ndarray]:
        """Get embedding by item ID."""
        results = self.collection.get(
            ids=[str(item_id)],
            include=['embeddings']
        )
        
        if results['embeddings'] and len(results['embeddings']) > 0:
            return np.array(results['embeddings'][0])
        return None

def get_vector_database(dataset_id: Union[str, int]) -> VectorDatabase:
    """Factory function to get the appropriate vector database implementation."""
    if settings.VECTOR_DB_TYPE == VectorDatabaseType.FAISS:
        return FAISSVectorDB(dataset_id)
    elif settings.VECTOR_DB_TYPE == VectorDatabaseType.PGVECTOR:
        return PgVectorDB(dataset_id)
    elif settings.VECTOR_DB_TYPE == VectorDatabaseType.CHROMA:
        return ChromaVectorDB(dataset_id)
    else:
        raise ValueError(f"Unsupported vector database type: {settings.VECTOR_DB_TYPE}")

# Backward compatibility
FAISSIndex = FAISSVectorDB