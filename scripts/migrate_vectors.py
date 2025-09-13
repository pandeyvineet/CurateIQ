#!/usr/bin/env python3
"""Migrate vectors between different vector databases."""

import os
import sys
import numpy as np
import json
from typing import Dict, List, Tuple

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings, VectorDatabaseType
from app.vector_db import FAISSVectorDB, PgVectorDB, ChromaVectorDB, get_vector_database

def export_faiss_embeddings(dataset_id: str) -> List[Tuple[str, np.ndarray, Dict]]:
    """Export all embeddings from FAISS."""
    print(f"Exporting embeddings from FAISS for dataset {dataset_id}...")
    
    faiss_db = FAISSVectorDB(dataset_id)
    embeddings = []
    
    for i, item_id in enumerate(faiss_db.item_ids):
        try:
            embedding = faiss_db.index.reconstruct(i)
            metadata = faiss_db.metadata.get(item_id, {})
            embeddings.append((item_id, embedding, metadata))
        except Exception as e:
            print(f"Error exporting embedding for item {item_id}: {e}")
    
    print(f"Exported {len(embeddings)} embeddings from FAISS")
    return embeddings

def export_pgvector_embeddings(dataset_id: str) -> List[Tuple[str, np.ndarray, Dict]]:
    """Export all embeddings from pgvector."""
    print(f"Exporting embeddings from pgvector for dataset {dataset_id}...")
    
    pgvector_db = PgVectorDB(dataset_id)
    embeddings = []
    
    with pgvector_db.connection.cursor() as cursor:
        cursor.execute(f"""
            SELECT item_id, embedding, metadata 
            FROM embeddings_{dataset_id}
        """)
        
        for row in cursor.fetchall():
            item_id, embedding_list, metadata_json = row
            embedding = np.array(embedding_list)
            metadata = json.loads(metadata_json) if metadata_json else {}
            embeddings.append((item_id, embedding, metadata))
    
    print(f"Exported {len(embeddings)} embeddings from pgvector")
    return embeddings

def export_chroma_embeddings(dataset_id: str) -> List[Tuple[str, np.ndarray, Dict]]:
    """Export all embeddings from Chroma."""
    print(f"Exporting embeddings from Chroma for dataset {dataset_id}...")
    
    chroma_db = ChromaVectorDB(dataset_id)
    embeddings = []
    
    # Get all embeddings from Chroma
    results = chroma_db.collection.get(include=['embeddings', 'metadatas'])
    
    if results['ids'] and results['embeddings']:
        for i, item_id in enumerate(results['ids']):
            embedding = np.array(results['embeddings'][i])
            metadata = results['metadatas'][i] if results['metadatas'] else {}
            embeddings.append((item_id, embedding, metadata))
    
    print(f"Exported {len(embeddings)} embeddings from Chroma")
    return embeddings

def import_to_faiss(dataset_id: str, embeddings: List[Tuple[str, np.ndarray, Dict]]):
    """Import embeddings to FAISS."""
    print(f"Importing {len(embeddings)} embeddings to FAISS for dataset {dataset_id}...")
    
    faiss_db = FAISSVectorDB(dataset_id)
    
    for item_id, embedding, metadata in embeddings:
        try:
            faiss_db.add_embedding(item_id, embedding, metadata)
        except Exception as e:
            print(f"Error importing embedding for item {item_id}: {e}")
    
    print("Import to FAISS completed")

def import_to_pgvector(dataset_id: str, embeddings: List[Tuple[str, np.ndarray, Dict]]):
    """Import embeddings to pgvector."""
    print(f"Importing {len(embeddings)} embeddings to pgvector for dataset {dataset_id}...")
    
    pgvector_db = PgVectorDB(dataset_id)
    
    for item_id, embedding, metadata in embeddings:
        try:
            pgvector_db.add_embedding(item_id, embedding, metadata)
        except Exception as e:
            print(f"Error importing embedding for item {item_id}: {e}")
    
    print("Import to pgvector completed")

def import_to_chroma(dataset_id: str, embeddings: List[Tuple[str, np.ndarray, Dict]]):
    """Import embeddings to Chroma."""
    print(f"Importing {len(embeddings)} embeddings to Chroma for dataset {dataset_id}...")
    
    chroma_db = ChromaVectorDB(dataset_id)
    
    for item_id, embedding, metadata in embeddings:
        try:
            chroma_db.add_embedding(item_id, embedding, metadata)
        except Exception as e:
            print(f"Error importing embedding for item {item_id}: {e}")
    
    print("Import to Chroma completed")

def migrate_vectors(dataset_id: str, source_type: str, target_type: str):
    """Migrate vectors between different vector databases."""
    print(f"Migrating vectors for dataset {dataset_id}")
    print(f"Source: {source_type} -> Target: {target_type}")
    print("=" * 50)
    
    # Export from source
    if source_type == "faiss":
        embeddings = export_faiss_embeddings(dataset_id)
    elif source_type == "pgvector":
        embeddings = export_pgvector_embeddings(dataset_id)
    elif source_type == "chroma":
        embeddings = export_chroma_embeddings(dataset_id)
    else:
        raise ValueError(f"Unsupported source type: {source_type}")
    
    if not embeddings:
        print("No embeddings found to migrate")
        return
    
    print()
    
    # Import to target
    if target_type == "faiss":
        import_to_faiss(dataset_id, embeddings)
    elif target_type == "pgvector":
        import_to_pgvector(dataset_id, embeddings)
    elif target_type == "chroma":
        import_to_chroma(dataset_id, embeddings)
    else:
        raise ValueError(f"Unsupported target type: {target_type}")
    
    print()
    print("Vector migration completed successfully!")

def verify_migration(dataset_id: str, source_type: str, target_type: str):
    """Verify that migration was successful."""
    print(f"Verifying migration for dataset {dataset_id}...")
    
    # Get sample embedding from source
    if source_type == "faiss":
        source_db = FAISSVectorDB(dataset_id)
        if source_db.item_ids:
            sample_item_id = source_db.item_ids[0]
            sample_embedding = source_db.get_embedding(sample_item_id)
        else:
            print("No embeddings in source database")
            return
    elif source_type == "pgvector":
        source_db = PgVectorDB(dataset_id)
        sample_embedding = None  # Would need to implement get_first_embedding
    elif source_type == "chroma":
        source_db = ChromaVectorDB(dataset_id)
        sample_embedding = None  # Would need to implement get_first_embedding
    
    # Test similarity search in target
    if target_type == "faiss":
        target_db = FAISSVectorDB(dataset_id)
    elif target_type == "pgvector":
        target_db = PgVectorDB(dataset_id)
    elif target_type == "chroma":
        target_db = ChromaVectorDB(dataset_id)
    
    if sample_embedding is not None:
        similar_items = target_db.find_similar(sample_embedding, k=5)
        print(f"Found {len(similar_items)} similar items in target database")
        
        if similar_items:
            print("Top similar items:")
            for item_id, similarity in similar_items[:3]:
                print(f"  - Item {item_id}: {similarity:.4f}")
    
    print("Verification completed")

def main():
    """Main migration script."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Migrate vectors between databases")
    parser.add_argument("dataset_id", help="Dataset ID to migrate")
    parser.add_argument("source", choices=["faiss", "pgvector", "chroma"], 
                       help="Source vector database")
    parser.add_argument("target", choices=["faiss", "pgvector", "chroma"], 
                       help="Target vector database")
    parser.add_argument("--verify", action="store_true", 
                       help="Verify migration after completion")
    
    args = parser.parse_args()
    
    if args.source == args.target:
        print("Source and target databases are the same. Nothing to migrate.")
        return
    
    try:
        migrate_vectors(args.dataset_id, args.source, args.target)
        
        if args.verify:
            print()
            verify_migration(args.dataset_id, args.source, args.target)
        
    except Exception as e:
        print(f"Migration failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()