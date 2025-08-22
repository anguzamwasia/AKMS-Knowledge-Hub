# ai_processing/semantic_search/embedding_service.py
from sentence_transformers import SentenceTransformer
import numpy as np
from typing import List, Optional
import logging
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

logger = logging.getLogger(__name__)

class EmbeddingService:
    def __init__(self, model_name: str = "all-MiniLM-L6-v2", qdrant_host: str = "localhost", qdrant_port: int = 6333):
        self.model = SentenceTransformer(model_name)
        self.qdrant_client = QdrantClient(host=qdrant_host, port=qdrant_port)
        self.collection_name = "academic_papers"
        
        # Initialize collection if it doesn't exist
        self._initialize_collection()
    
    def _initialize_collection(self):
        """Initialize Qdrant collection if it doesn't exist"""
        try:
            collections = self.qdrant_client.get_collections()
            collection_names = [col.name for col in collections.collections]
            
            if self.collection_name not in collection_names:
                self.qdrant_client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=self.model.get_sentence_embedding_dimension(),
                        distance=Distance.COSINE
                    )
                )
                logger.info(f"Created Qdrant collection: {self.collection_name}")
        except Exception as e:
            logger.error(f"Error initializing Qdrant collection: {e}")
    
    def generate_embeddings(self, texts: List[str]) -> np.ndarray:
        """Generate embeddings for a list of texts"""
        return self.model.encode(texts, show_progress_bar=True)
    
    def index_paper(self, paper_id: str, title: str, abstract: str, metadata: dict):
        """Index a paper in the vector database"""
        try:
            # Combine title and abstract for embedding
            text = f"{title}. {abstract}"
            embedding = self.generate_embeddings([text])[0]
            
            # Create point structure
            point = PointStruct(
                id=paper_id,
                vector=embedding.tolist(),
                payload={
                    "paper_id": paper_id,
                    "title": title,
                    "abstract": abstract,
                    **metadata
                }
            )
            
            # Upsert to Qdrant
            self.qdrant_client.upsert(
                collection_name=self.collection_name,
                points=[point]
            )
            
            logger.info(f"Indexed paper {paper_id} in vector database")
            
        except Exception as e:
            logger.error(f"Error indexing paper {paper_id}: {e}")
    
    def semantic_search(self, query: str, limit: int = 10) -> List[dict]:
        """Perform semantic search on indexed papers"""
        try:
            # Generate query embedding
            query_embedding = self.generate_embeddings([query])[0]
            
            # Search in Qdrant
            search_result = self.qdrant_client.search(
                collection_name=self.collection_name,
                query_vector=query_embedding.tolist(),
                limit=limit
            )
            
            # Format results
            results = []
            for hit in search_result:
                results.append({
                    "paper_id": hit.payload["paper_id"],
                    "title": hit.payload["title"],
                    "abstract": hit.payload["abstract"],
                    "score": hit.score
                })
            
            return results
            
        except Exception as e:
            logger.error(f"Error performing semantic search: {e}")
            return []