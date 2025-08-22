# data_ingestion/api_clients/crossref_client.py
import requests
import backoff
from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)

class CrossrefClient:
    BASE_URL = "https://api.crossref.org"
    
    def __init__(self, mailto: str = "akms@example.com"):
        self.mailto = mailto
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': f'AKMS/1.0 (mailto:{mailto})',
            'Accept': 'application/json'
        })
    
    @backoff.on_exception(backoff.expo, requests.exceptions.RequestException, max_tries=3)
    def search_works(self, query: str, rows: int = 20, offset: int = 0) -> Optional[Dict]:
        params = {
            'query': query,
            'rows': rows,
            'offset': offset,
            'filter': 'has-full-text:true,type:journal-article',
            'mailto': self.mailto
        }
        
        try:
            response = self.session.get(f"{self.BASE_URL}/works", params=params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Crossref API error: {e}")
            return None
    
    def get_work(self, doi: str) -> Optional[Dict]:
        try:
            response = self.session.get(f"{self.BASE_URL}/works/{doi}", 
                                      params={'mailto': self.mailto})
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Crossref API error for DOI {doi}: {e}")
            return None

# data_ingestion/api_clients/semantic_scholar_client.py
import requests
from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)

class SemanticScholarClient:
    BASE_URL = "https://api.semanticscholar.org/graph/v1"
    
    def __init__(self, api_key: Optional[str] = None):
        self.session = requests.Session()
        headers = {'Accept': 'application/json'}
        if api_key:
            headers['x-api-key'] = api_key
        self.session.headers.update(headers)
    
    def search_papers(self, query: str, limit: int = 20, fields: List[str] = None) -> Optional[Dict]:
        if fields is None:
            fields = [
                'paperId', 'title', 'abstract', 'year', 'citationCount', 
                'referenceCount', 'authors', 'publicationVenue'
            ]
        
        params = {
            'query': query,
            'limit': limit,
            'fields': ','.join(fields)
        }
        
        try:
            response = self.session.get(f"{self.BASE_URL}/paper/search", params=params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Semantic Scholar API error: {e}")
            return None

    def get_paper(self, paper_id: str, fields: List[str] = None) -> Optional[Dict]:
        if fields is None:
            fields = [
                'paperId', 'title', 'abstract', 'year', 'citationCount', 
                'referenceCount', 'authors', 'publicationVenue', 'references',
                'citations', 'tldr'
            ]
        
        try:
            response = self.session.get(
                f"{self.BASE_URL}/paper/{paper_id}",
                params={'fields': ','.join(fields)}
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Semantic Scholar API error for paper {paper_id}: {e}")
            return None