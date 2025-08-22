# frontend/app.py
import os
from flask import Flask, render_template, request, jsonify
import requests
from typing import Dict, List, Optional
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__)

# Configuration from environment variables
NEO4J_URL = os.getenv('NEO4J_URL', 'http://localhost:7474')
NEO4J_USER = os.getenv('NEO4J_USER', 'neo4j')
NEO4J_PASSWORD = os.getenv('NEO4J_PASSWORD', 'akms_password')
QDRAINT_URL = os.getenv('QDRAINT_URL', 'http://localhost:6333')

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/health')
def health_check():
    """Health check endpoint to verify services are running"""
    services_status = {
        'flask': 'running',
        'neo4j': check_neo4j_connection(),
        'qdrant': check_qdrant_connection()
    }
    return jsonify(services_status)

def check_neo4j_connection() -> str:
    """Check if Neo4j is accessible"""
    try:
        response = requests.get(
            f"{NEO4J_URL}/db/neo4j/",
            auth=(NEO4J_USER, NEO4J_PASSWORD),
            timeout=5
        )
        return 'connected' if response.status_code == 200 else 'unavailable'
    except Exception as e:
        logger.error(f"Neo4j connection error: {e}")
        return 'error'

def check_qdrant_connection() -> str:
    """Check if Qdrant is accessible"""
    try:
        response = requests.get(f"{QDRAINT_URL}/collections", timeout=5)
        return 'connected' if response.status_code == 200 else 'unavailable'
    except Exception as e:
        logger.error(f"Qdrant connection error: {e}")
        return 'error'

@app.route('/search')
def search():
    query = request.args.get('q', '')
    search_type = request.args.get('type', 'semantic')
    
    if not query:
        return jsonify({'error': 'Query parameter is required', 'results': []})
    
    if search_type == 'semantic':
        results = semantic_search(query)
    else:
        results = traditional_search(query)
    
    return jsonify(results)

@app.route('/paper/<paper_id>')
def get_paper(paper_id):
    paper_data = get_paper_from_kg(paper_id)
    
    if paper_data:
        related = get_related_papers(paper_id)
        paper_data['related'] = related
        return jsonify(paper_data)
    else:
        return jsonify({'error': 'Paper not found'}), 404

@app.route('/visualizations')
def get_visualizations():
    viz_type = request.args.get('type', 'trends')
    
    if viz_type == 'trends':
        data = get_research_trends()
    elif viz_type == 'network':
        data = get_collaboration_network()
    elif viz_type == 'geospatial':
        data = get_geospatial_data()
    else:
        return jsonify({'error': 'Invalid visualization type'}), 400
    
    return jsonify(data)

@app.route('/topics')
def get_topics():
    limit = request.args.get('limit', 10, type=int)
    topics = get_popular_topics(limit)
    return jsonify(topics)

@app.route('/authors')
def get_authors():
    limit = request.args.get('limit', 10, type=int)
    authors = get_prolific_authors(limit)
    return jsonify(authors)

def semantic_search(query: str) -> Dict:
    """Perform semantic search using Qdrant"""
    try:
        # Generate embedding (simplified for demo)
        embedding = generate_embedding(query)
        
        # Search Qdrant
        response = requests.post(
            f"{QDRAINT_URL}/collections/academic_papers/points/search",
            json={
                "vector": embedding,
                "limit": 10,
                "with_payload": True,
                "with_vector": False
            },
            timeout=10
        )
        response.raise_for_status()
        
        results = response.json().get('result', [])
        formatted_results = []
        
        for result in results:
            payload = result.get('payload', {})
            formatted_results.append({
                'id': payload.get('paper_id', ''),
                'title': payload.get('title', ''),
                'abstract': payload.get('abstract', ''),
                'score': result.get('score', 0),
                'authors': payload.get('authors', []),
                'year': payload.get('year', '')
            })
        
        return {'results': formatted_results, 'type': 'semantic'}
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Semantic search request error: {e}")
        return {'error': 'Search service unavailable', 'results': []}
    except Exception as e:
        logger.error(f"Semantic search error: {e}")
        return {'error': str(e), 'results': []}

def traditional_search(query: str) -> Dict:
    """Perform traditional keyword-based search using Neo4j"""
    try:
        # Cypher query for keyword search
        cypher_query = """
        MATCH (p:Paper)
        WHERE p.title =~ $query OR p.abstract =~ $query
        RETURN p.id AS id, p.title AS title, p.abstract AS abstract, 
               p.year AS year, p.citation_count AS citations
        LIMIT 20
        """
        
        # Execute query
        response = requests.post(
            f"{NEO4J_URL}/db/neo4j/tx/commit",
            auth=(NEO4J_USER, NEO4J_PASSWORD),
            json={
                "statements": [{
                    "statement": cypher_query,
                    "parameters": {"query": f"(?i).*{query}.*"}
                }]
            },
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        response.raise_for_status()
        
        results = []
        data = response.json()
        
        for record in data['results'][0]['data']:
            result = record['row']
            results.append({
                'id': result[0],
                'title': result[1],
                'abstract': result[2],
                'year': result[3],
                'citations': result[4]
            })
        
        return {'results': results, 'type': 'traditional'}
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Traditional search request error: {e}")
        return {'error': 'Database service unavailable', 'results': []}
    except Exception as e:
        logger.error(f"Traditional search error: {e}")
        return {'error': str(e), 'results': []}

def get_paper_from_kg(paper_id: str) -> Optional[Dict]:
    """Get paper details from Neo4j knowledge graph"""
    try:
        cypher_query = """
        MATCH (p:Paper {id: $paper_id})
        OPTIONAL MATCH (a:Author)-[:AUTHORED]->(p)
        OPTIONAL MATCH (p)-[:PUBLISHED_IN]->(j:Journal)
        OPTIONAL MATCH (p)-[:HAS_TOPIC]->(t:Topic)
        RETURN p.id AS id, p.title AS title, p.abstract AS abstract,
               p.year AS year, p.citation_count AS citations,
               COLLECT(DISTINCT {name: a.full_name, id: a.id}) AS authors,
               COLLECT(DISTINCT {name: j.name, id: j.id}) AS journals,
               COLLECT(DISTINCT {name: t.name, id: t.id}) AS topics
        """
        
        response = requests.post(
            f"{NEO4J_URL}/db/neo4j/tx/commit",
            auth=(NEO4J_USER, NEO4J_PASSWORD),
            json={
                "statements": [{
                    "statement": cypher_query,
                    "parameters": {"paper_id": paper_id}
                }]
            },
            timeout=10
        )
        response.raise_for_status()
        
        data = response.json()
        if data['results'][0]['data']:
            record = data['results'][0]['data'][0]['row']
            return {
                'id': record[0],
                'title': record[1],
                'abstract': record[2],
                'year': record[3],
                'citations': record[4],
                'authors': record[5],
                'journals': record[6],
                'topics': record[7]
            }
        return None
        
    except Exception as e:
        logger.error(f"Error getting paper from KG: {e}")
        return None

def get_related_papers(paper_id: str, limit: int = 5) -> List[Dict]:
    """Get related papers based on citations and topics"""
    try:
        cypher_query = """
        MATCH (p:Paper {id: $paper_id})
        OPTIONAL MATCH (p)-[:CITES]->(cited:Paper)
        OPTIONAL MATCH (citing:Paper)-[:CITES]->(p)
        OPTIONAL MATCH (p)-[:HAS_TOPIC]->(t:Topic)<-[:HAS_TOPIC]-(related:Paper)
        WHERE related <> p
        WITH COLLECT(DISTINCT cited) + COLLECT(DISTINCT citing) + COLLECT(DISTINCT related) AS all_related
        UNWIND all_related AS paper
        RETURN DISTINCT paper.id AS id, paper.title AS title, 
               paper.year AS year, paper.citation_count AS citations
        LIMIT $limit
        """
        
        response = requests.post(
            f"{NEO4J_URL}/db/neo4j/tx/commit",
            auth=(NEO4J_USER, NEO4J_PASSWORD),
            json={
                "statements": [{
                    "statement": cypher_query,
                    "parameters": {"paper_id": paper_id, "limit": limit}
                }]
            },
            timeout=10
        )
        response.raise_for_status()
        
        results = []
        data = response.json()
        
        for record in data['results'][0]['data']:
            row = record['row']
            results.append({
                'id': row[0],
                'title': row[1],
                'year': row[2],
                'citations': row[3]
            })
        
        return results
        
    except Exception as e:
        logger.error(f"Error getting related papers: {e}")
        return []

def get_research_trends() -> Dict:
    """Get research trends data for visualization"""
    try:
        cypher_query = """
        MATCH (p:Paper)
        WHERE p.year IS NOT NULL
        WITH p.year AS year, COUNT(p) AS count
        RETURN year, count
        ORDER BY year
        """
        
        response = requests.post(
            f"{NEO4J_URL}/db/neo4j/tx/commit",
            auth=(NEO4J_USER, NEO4J_PASSWORD),
            json={"statements": [{"statement": cypher_query}]},
            timeout=10
        )
        response.raise_for_status()
        
        data = response.json()
        trends = []
        
        for record in data['results'][0]['data']:
            row = record['row']
            trends.append({'year': row[0], 'count': row[1]})
        
        return {'trends': trends}
        
    except Exception as e:
        logger.error(f"Error getting research trends: {e}")
        return {'trends': []}

def get_collaboration_network() -> Dict:
    """Get collaboration network data"""
    try:
        cypher_query = """
        MATCH (a1:Author)-[:AUTHORED]->(p:Paper)<-[:AUTHORED]-(a2:Author)
        WHERE a1.id < a2.id
        WITH a1, a2, COUNT(p) AS collaboration_strength
        WHERE collaboration_strength > 0
        RETURN a1.full_name AS author1, a2.full_name AS author2, 
               collaboration_strength AS weight
        ORDER BY collaboration_strength DESC
        LIMIT 100
        """
        
        response = requests.post(
            f"{NEO4J_URL}/db/neo4j/tx/commit",
            auth=(NEO4J_USER, NEO4J_PASSWORD),
            json={"statements": [{"statement": cypher_query}]},
            timeout=10
        )
        response.raise_for_status()
        
        data = response.json()
        collaborations = []
        
        for record in data['results'][0]['data']:
            row = record['row']
            collaborations.append({
                'source': row[0],
                'target': row[1],
                'weight': row[2]
            })
        
        return {'collaborations': collaborations}
        
    except Exception as e:
        logger.error(f"Error getting collaboration network: {e}")
        return {'collaborations': []}

def get_geospatial_data() -> Dict:
    """Get geospatial data for mapping"""
    try:
        # Sample data - in production, this would come from PostGIS
        return {
            'locations': [
                {'name': 'Stanford University', 'lat': 37.4275, 'lng': -122.1697, 'papers': 150},
                {'name': 'MIT', 'lat': 42.3601, 'lng': -71.0942, 'papers': 200},
                {'name': 'UC Berkeley', 'lat': 37.8715, 'lng': -122.2730, 'papers': 180},
                {'name': 'Cambridge University', 'lat': 52.2053, 'lng': 0.1218, 'papers': 170},
                {'name': 'ETH Zurich', 'lat': 47.3769, 'lng': 8.5417, 'papers': 120}
            ]
        }
        
    except Exception as e:
        logger.error(f"Error getting geospatial data: {e}")
        return {'locations': []}

def get_popular_topics(limit: int = 10) -> List[Dict]:
    """Get most popular research topics"""
    try:
        cypher_query = """
        MATCH (t:Topic)<-[:HAS_TOPIC]-(p:Paper)
        WITH t, COUNT(p) AS paper_count
        RETURN t.name AS topic, paper_count
        ORDER BY paper_count DESC
        LIMIT $limit
        """
        
        response = requests.post(
            f"{NEO4J_URL}/db/neo4j/tx/commit",
            auth=(NEO4J_USER, NEO4J_PASSWORD),
            json={
                "statements": [{
                    "statement": cypher_query,
                    "parameters": {"limit": limit}
                }]
            },
            timeout=10
        )
        response.raise_for_status()
        
        data = response.json()
        topics = []
        
        for record in data['results'][0]['data']:
            row = record['row']
            topics.append({'topic': row[0], 'count': row[1]})
        
        return topics
        
    except Exception as e:
        logger.error(f"Error getting popular topics: {e}")
        return []

def get_prolific_authors(limit: int = 10) -> List[Dict]:
    """Get most prolific authors"""
    try:
        cypher_query = """
        MATCH (a:Author)-[:AUTHORED]->(p:Paper)
        WITH a, COUNT(p) AS paper_count
        RETURN a.full_name AS author, paper_count
        ORDER BY paper_count DESC
        LIMIT $limit
        """
        
        response = requests.post(
            f"{NEO4J_URL}/db/neo4j/tx/commit",
            auth=(NEO4J_USER, NEO4J_PASSWORD),
            json={
                "statements": [{
                    "statement": cypher_query,
                    "parameters": {"limit": limit}
                }]
            },
            timeout=10
        )
        response.raise_for_status()
        
        data = response.json()
        authors = []
        
        for record in data['results'][0]['data']:
            row = record['row']
            authors.append({'author': row[0], 'count': row[1]})
        
        return authors
        
    except Exception as e:
        logger.error(f"Error getting prolific authors: {e}")
        return []

def generate_embedding(text: str) -> List[float]:
    """Generate embedding for text (simplified version)"""
    # In production, this would call the Sentence Transformers service
    # For demo purposes, return a dummy embedding
    return [0.1] * 384

if __name__ == '__main__':
    # Check if required services are available
    neo4j_status = check_neo4j_connection()
    qdrant_status = check_qdrant_connection()
    
    logger.info(f"Neo4j status: {neo4j_status}")
    logger.info(f"Qdrant status: {qdrant_status}")
    
    if neo4j_status != 'connected':
        logger.warning("Neo4j is not connected. Some features may not work.")
    
    if qdrant_status != 'connected':
        logger.warning("Qdrant is not connected. Semantic search may not work.")
    
    app.run(host='0.0.0.0', port=5000, debug=True)