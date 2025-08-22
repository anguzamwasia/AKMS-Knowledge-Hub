# knowledge_graph/graph_construction/topic_extractor.py
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import LatentDirichletAllocation
from typing import List, Dict, Tuple
import numpy as np
import logging

logger = logging.getLogger(__name__)

class TopicExtractor:
    def __init__(self, n_topics: int = 50, max_features: int = 1000):
        self.n_topics = n_topics
        self.vectorizer = TfidfVectorizer(
            max_features=max_features,
            stop_words='english',
            ngram_range=(1, 2)
        )
        self.lda = LatentDirichletAllocation(
            n_components=n_topics,
            random_state=42
        )
        self.feature_names = []
    
    def fit(self, documents: List[str]):
        """Fit the topic model to documents"""
        if not documents:
            logger.warning("No documents provided for topic modeling")
            return
        
        try:
            # Vectorize documents
            X = self.vectorizer.fit_transform(documents)
            self.feature_names = self.vectorizer.get_feature_names_out()
            
            # Fit LDA model
            self.lda.fit(X)
            
        except Exception as e:
            logger.error(f"Error fitting topic model: {e}")
    
    def get_topics(self, n_words: int = 10) -> List[List[Tuple[str, float]]]:
        """Get the top words for each topic"""
        topics = []
        for topic_idx, topic in enumerate(self.lda.components_):
            top_words_idx = topic.argsort()[:-n_words - 1:-1]
            top_words = [(self.feature_names[i], topic[i]) for i in top_words_idx]
            topics.append(top_words)
        return topics
    
    def predict_topics(self, documents: List[str]) -> List[List[Tuple[int, float]]]:
        """Predict topics for new documents"""
        if not hasattr(self.lda, 'components_'):
            logger.error("Topic model not fitted yet")
            return []
        
        try:
            X = self.vectorizer.transform(documents)
            topic_distributions = self.lda.transform(X)
            
            # Get top topics for each document
            results = []
            for dist in topic_distributions:
                top_topics = sorted(enumerate(dist), key=lambda x: x[1], reverse=True)[:3]
                results.append(top_topics)
            
            return results
            
        except Exception as e:
            logger.error(f"Error predicting topics: {e}")
            return []