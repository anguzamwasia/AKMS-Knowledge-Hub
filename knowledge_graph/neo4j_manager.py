# knowledge_graph/neo4j_manager.py
from neo4j import GraphDatabase
from typing import List, Dict, Any
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class Neo4jManager:
    def __init__(self, uri: str, user: str, password: str):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
    
    def close(self):
        self.driver.close()
    
    def create_constraints(self):
        """Create necessary constraints for the graph"""
        with self.driver.session() as session:
            constraints = [
                "CREATE CONSTRAINT paper_id IF NOT EXISTS FOR (p:Paper) REQUIRE p.id IS UNIQUE",
                "CREATE CONSTRAINT author_id IF NOT EXISTS FOR (a:Author) REQUIRE a.id IS UNIQUE",
                "CREATE CONSTRAINT journal_id IF NOT EXISTS FOR (j:Journal) REQUIRE j.id IS UNIQUE",
                "CREATE CONSTRAINT topic_id IF NOT EXISTS FOR (t:Topic) REQUIRE t.id IS UNIQUE"
            ]
            
            for constraint in constraints:
                try:
                    session.run(constraint)
                except Exception as e:
                    logger.warning(f"Could not create constraint: {e}")
    
    def create_paper(self, paper_data: Dict[str, Any]):
        """Create a paper node and related entities"""
        with self.driver.session() as session:
            # Create paper
            query = """
            MERGE (p:Paper {id: $doi})
            SET p.title = $title,
                p.abstract = $abstract,
                p.publication_date = $publication_date,
                p.citation_count = $citation_count,
                p.reference_count = $reference_count,
                p.source = $source,
                p.processed_at = datetime()
            """
            
            session.run(query, **paper_data)
            
            # Create authors and relationships
            for author in paper_data.get('authors', []):
                author_id = f"{author.get('forename', '')}_{author.get('surname', '')}".lower().replace(' ', '_')
                author_query = """
                MERGE (a:Author {id: $author_id})
                SET a.forename = $forename,
                    a.surname = $surname,
                    a.full_name = $full_name
                MERGE (a)-[:AUTHORED]->(p:Paper {id: $doi})
                """
                
                session.run(author_query, {
                    'author_id': author_id,
                    'forename': author.get('forename', ''),
                    'surname': author.get('surname', ''),
                    'full_name': f"{author.get('forename', '')} {author.get('surname', '')}",
                    'doi': paper_data['doi']
                })
            
            # Create journal and relationship
            if paper_data.get('journal'):
                journal_query = """
                MERGE (j:Journal {id: $journal_id})
                SET j.name = $journal_name
                MERGE (p:Paper {id: $doi})-[:PUBLISHED_IN]->(j)
                """
                
                session.run(journal_query, {
                    'journal_id': paper_data['journal'].lower().replace(' ', '_'),
                    'journal_name': paper_data['journal'],
                    'doi': paper_data['doi']
                })
    
    def create_citation_relationships(self, citing_doi: str, cited_dois: List[str]):
        """Create citation relationships between papers"""
        with self.driver.session() as session:
            for cited_doi in cited_dois:
                query = """
                MATCH (citing:Paper {id: $citing_doi})
                MATCH (cited:Paper {id: $cited_doi})
                MERGE (citing)-[r:CITES]->(cited)
                SET r.created_at = datetime()
                """
                
                session.run(query, {
                    'citing_doi': citing_doi,
                    'cited_doi': cited_doi
                })
    
    def find_similar_papers(self, paper_id: str, limit: int = 10) -> List[Dict]:
        """Find similar papers using graph algorithms"""
        with self.driver.session() as session:
            query = """
            MATCH (p:Paper {id: $paper_id})
            MATCH (p)-[:HAS_TOPIC]->(t:Topic)<-[:HAS_TOPIC]-(similar:Paper)
            WHERE p <> similar
            WITH similar, COUNT(t) AS common_topics
            RETURN similar.id AS doi, similar.title AS title, common_topics
            ORDER BY common_topics DESC
            LIMIT $limit
            """
            
            result = session.run(query, {'paper_id': paper_id, 'limit': limit})
            return [dict(record) for record in result]