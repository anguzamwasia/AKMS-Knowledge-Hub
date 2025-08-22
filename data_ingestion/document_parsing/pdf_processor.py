# data_ingestion/document_parsing/pdf_processor.py
import requests
from typing import Dict, Optional
import xml.etree.ElementTree as ET
import logging
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)

class PDFProcessor:
    def __init__(self, grobid_url: str = "http://grobid:8070"):
        self.grobid_url = grobid_url
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    def process_pdf(self, pdf_url: str, service: str = "processFulltextDocument") -> Optional[Dict]:
        """
        Process PDF using GROBID service
        Available services: processHeaderDocument, processFulltextDocument, processReferences
        """
        try:
            # Download PDF
            response = requests.get(pdf_url, timeout=30)
            response.raise_for_status()
            pdf_content = response.content
            
            # Send to GROBID
            files = {'input': ('document.pdf', pdf_content, 'application/pdf')}
            grobid_response = requests.post(
                f"{self.grobid_url}/api/{service}",
                files=files,
                timeout=60
            )
            grobid_response.raise_for_status()
            
            # Parse TEI XML response
            return self.parse_tei(grobid_response.text)
            
        except Exception as e:
            logger.error(f"Error processing PDF {pdf_url}: {e}")
            return None
    
    def parse_tei(self, tei_xml: str) -> Dict:
        """Parse GROBID TEI XML output into structured data"""
        try:
            root = ET.fromstring(tei_xml)
            namespaces = {'tei': 'http://www.tei-c.org/ns/1.0'}
            
            # Extract title
            title_elem = root.find('.//tei:title[@type="main"]', namespaces)
            title = title_elem.text if title_elem is not None else ""
            
            # Extract abstract
            abstract_elem = root.find('.//tei:abstract', namespaces)
            abstract = ET.tostring(abstract_elem, encoding='unicode', method='text') if abstract_elem else ""
            
            # Extract authors
            authors = []
            for author_elem in root.findall('.//tei:author', namespaces):
                pers_name = author_elem.find('tei:persName', namespaces)
                if pers_name is not None:
                    forename = pers_name.find('tei:forename', namespaces)
                    surname = pers_name.find('tei:surname', namespaces)
                    author = {
                        'forename': forename.text if forename is not None else "",
                        'surname': surname.text if surname is not None else ""
                    }
                    authors.append(author)
            
            # Extract references
            references = []
            for ref_elem in root.findall('.//tei:listBibl/tei:biblStruct', namespaces):
                title_elem = ref_elem.find('.//tei:title', namespaces)
                authors_elems = ref_elem.findall('.//tei:author', namespaces)
                
                ref = {
                    'title': title_elem.text if title_elem is not None else "",
                    'authors': [self._parse_author(auth, namespaces) for auth in authors_elems]
                }
                references.append(ref)
            
            return {
                'title': title.strip(),
                'abstract': abstract.strip(),
                'authors': authors,
                'references': references
            }
            
        except Exception as e:
            logger.error(f"Error parsing TEI XML: {e}")
            return {}
    
    def _parse_author(self, author_elem, namespaces) -> Dict:
        pers_name = author_elem.find('tei:persName', namespaces)
        if pers_name is not None:
            forename = pers_name.find('tei:forename', namespaces)
            surname = pers_name.find('tei:surname', namespaces)
            return {
                'forename': forename.text if forename is not None else "",
                'surname': surname.text if surname is not None else ""
            }
        return {}