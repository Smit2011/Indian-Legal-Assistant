"""
Vector Store Module for Indian Legal Assistant
Handles ChromaDB operations for storing and retrieving law embeddings
"""
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
from typing import List, Dict, Optional
import uuid
import os

from config import (
    VECTOR_DB_DIR, 
    EMBEDDING_MODEL_NAME, 
    COLLECTION_NAME,
    TOP_K_RESULTS
)
from data_loader import load_all_law_documents, download_all_laws


class LegalVectorStore:
    """Vector store for Indian legal documents using ChromaDB"""
    
    def __init__(self):
        """Initialize the vector store with embedding model and ChromaDB client"""
        print("🔄 Initializing Legal Vector Store...")
        
        # Initialize embedding model
        print(f"📦 Loading embedding model: {EMBEDDING_MODEL_NAME}")
        self.embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
        
        # Initialize ChromaDB with persistent storage
        print(f"💾 Initializing ChromaDB at: {VECTOR_DB_DIR}")
        self.client = chromadb.PersistentClient(
            path=str(VECTOR_DB_DIR),
            settings=Settings(anonymized_telemetry=False)
        )
        
        # Get or create main collection (permanent legal data)
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"description": "Indian Legal Documents for RAG"}
        )
        
        # Uploaded documents collection
        self._uploaded_collection = None
        
        print(f"✅ Vector store initialized. Documents in collection: {self.collection.count()}")
    
    def get_uploaded_collection(self):
        """Get or create the collection for uploaded PDF documents"""
        if self._uploaded_collection is None:
            self._uploaded_collection = self.client.get_or_create_collection(
                name="uploaded_documents",
                metadata={"description": "User-uploaded legal documents"}
            )
        return self._uploaded_collection
    
    def build_index(self, force_rebuild: bool = False) -> int:
        """Build the vector index from all law documents"""
        current_count = self.collection.count()
        
        if current_count > 0 and not force_rebuild:
            print(f"ℹ️ Index already exists with {current_count} documents. Use force_rebuild=True to rebuild.")
            return current_count
        
        if force_rebuild and current_count > 0:
            print("🗑️ Clearing existing collection...")
            # Delete the collection and recreate it
            self.client.delete_collection(COLLECTION_NAME)
            self.collection = self.client.create_collection(
                name=COLLECTION_NAME,
                metadata={"description": "Indian Legal Documents for RAG"}
            )
        
        # Download law files if needed
        print("📥 Ensuring all law files are available...")
        download_all_laws()
        
        # Load all documents
        print("📚 Loading all law documents...")
        documents = load_all_law_documents()
        
        if not documents:
            print("❌ No documents loaded!")
            return 0
        
        # Add documents in batches
        print(f"🔄 Indexing {len(documents)} documents...")
        batch_size = 100
        
        for i in range(0, len(documents), batch_size):
            batch = documents[i:i + batch_size]
            
            texts = [doc["text"] for doc in batch]
            metadatas = [doc["metadata"] for doc in batch]
            ids = [str(uuid.uuid4()) for _ in batch]
            
            # Generate embeddings
            embeddings = self.embedding_model.encode(texts).tolist()
            
            # Add to collection
            self.collection.add(
                documents=texts,
                embeddings=embeddings,
                metadatas=metadatas,
                ids=ids
            )
            
            print(f"  ✅ Indexed {min(i + batch_size, len(documents))}/{len(documents)} documents")
        
        final_count = self.collection.count()
        print(f"✅ Indexing complete! Total documents: {final_count}")
        return final_count
    
    def search(
        self, 
        query: str, 
        n_results: int = TOP_K_RESULTS,
        act_filter: Optional[str] = None,
        include_uploaded: bool = True
    ) -> List[Dict]:
        """Search for relevant legal documents from both permanent and uploaded collections"""
        # Generate query embedding
        query_embedding = self.embedding_model.encode(query).tolist()
        
        # Prepare filter if act is specified
        where_filter = None
        if act_filter:
            where_filter = {"act": act_filter}
        
        # Search permanent collection
        formatted_results = []
        if self.collection.count() > 0:
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=n_results,
                where=where_filter,
                include=["documents", "metadatas", "distances"]
            )
            if results and results["documents"]:
                for i, doc in enumerate(results["documents"][0]):
                    formatted_results.append({
                        "document": doc,
                        "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                        "distance": results["distances"][0][i] if results["distances"] else 0,
                        "relevance_score": 1 - results["distances"][0][i] if results["distances"] else 1,
                        "source_type": "permanent"
                    })
        
        # Search uploaded collection if it exists and has data
        if include_uploaded:
            uploaded_col = self.get_uploaded_collection()
            if uploaded_col.count() > 0:
                try:
                    up_results = uploaded_col.query(
                        query_embeddings=[query_embedding],
                        n_results=min(n_results, uploaded_col.count()),
                        where=where_filter,
                        include=["documents", "metadatas", "distances"]
                    )
                    if up_results and up_results["documents"]:
                        for i, doc in enumerate(up_results["documents"][0]):
                            formatted_results.append({
                                "document": doc,
                                "metadata": up_results["metadatas"][0][i] if up_results["metadatas"] else {},
                                "distance": up_results["distances"][0][i] if up_results["distances"] else 0,
                                "relevance_score": 1 - up_results["distances"][0][i] if up_results["distances"] else 1,
                                "source_type": "uploaded"
                            })
                except Exception as e:
                    print(f"⚠️ Uploaded collection search failed: {e}")
        
        # Sort all results by relevance and take top n_results
        formatted_results.sort(key=lambda x: x["relevance_score"], reverse=True)
        return formatted_results[:n_results]
    
    def get_stats(self) -> Dict:
        """Get statistics about the vector store"""
        count = self.collection.count()
        
        # Get sample to understand distribution
        if count > 0:
            sample = self.collection.peek(limit=100)
            acts = {}
            if sample and sample["metadatas"]:
                for meta in sample["metadatas"]:
                    act = meta.get("short_name", "Unknown")
                    acts[act] = acts.get(act, 0) + 1
        else:
            acts = {}
        
        # Uploaded documents count
        uploaded_count = 0
        try:
            uploaded_col = self.get_uploaded_collection()
            uploaded_count = uploaded_col.count()
        except Exception:
            pass
        
        return {
            "total_documents": count,
            "uploaded_documents": uploaded_count,
            "collection_name": COLLECTION_NAME,
            "embedding_model": EMBEDDING_MODEL_NAME,
            "sample_distribution": acts
        }


# Singleton instance
_vector_store_instance: Optional[LegalVectorStore] = None


def get_vector_store() -> LegalVectorStore:
    """Get or create the vector store singleton"""
    global _vector_store_instance
    if _vector_store_instance is None:
        _vector_store_instance = LegalVectorStore()
    return _vector_store_instance


if __name__ == "__main__":
    # Test the vector store
    store = get_vector_store()
    
    # Build index if empty
    if store.collection.count() == 0:
        store.build_index()
    
    # Print stats
    print("\n📊 Vector Store Stats:")
    stats = store.get_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")
    
    # Test search
    print("\n🔍 Testing search...")
    test_query = "What is the punishment for murder?"
    results = store.search(test_query, n_results=3)
    
    print(f"\nSearch results for: '{test_query}'")
    for i, result in enumerate(results, 1):
        print(f"\n--- Result {i} (Score: {result['relevance_score']:.3f}) ---")
        print(f"Act: {result['metadata'].get('short_name', 'N/A')}")
        print(f"Section: {result['metadata'].get('section', 'N/A')}")
        print(f"Title: {result['metadata'].get('section_title', 'N/A')}")
