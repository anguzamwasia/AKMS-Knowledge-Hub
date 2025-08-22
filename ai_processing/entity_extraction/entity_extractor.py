# ai_processing/entity_extraction/entity_extractor.py
import spacy
from typing import List, Dict
import re
import logging
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut

logger = logging.getLogger(__name__)

class EntityExtractor:
    def __init__(self):
        try:
            self.nlp = spacy.load("en_core_web_sm")
            self.geolocator = Nominatim(user_agent="akms_geocoder")
        except Exception as e:
            logger.error(f"Error loading spaCy model: {e}")
            self.nlp = None
    
    def extract_entities(self, text: str) -> Dict[str, List[str]]:
        """Extract named entities from text"""
        if not self.nlp or not text:
            return {}
        
        try:
            doc = self.nlp(text)
            entities = {
                "PERSON": [],
                "ORG": [],
                "GPE": [],  # Geographical Political Entities (countries, cities, states)
                "LOC": [],  # Non-GPE locations
                "DATE": [],
                "MONEY": [],
                "FUNDING": self._extract_funding(text)
            }
            
            for ent in doc.ents:
                if ent.label_ in entities and ent.text not in entities[ent.label_]:
                    entities[ent.label_].append(ent.text)
            
            return entities
            
        except Exception as e:
            logger.error(f"Error extracting entities: {e}")
            return {}
    
    def _extract_funding(self, text: str) -> List[str]:
        """Extract funding information using regex patterns"""
        funding_patterns = [
            r"funded by ([^.,;:]*)",
            r"supported by ([^.,;:]*)",
            r"grant ([A-Z0-9\-]+)",
            r"award ([A-Z0-9\-]+)",
            r"contract ([A-Z0-9\-]+)"
        ]
        
        funding_sources = []
        for pattern in funding_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            funding_sources.extend(matches)
        
        return list(set(funding_sources))
    
    def geocode_locations(self, locations: List[str]) -> List[Dict]:
        """Geocode location names to coordinates"""
        geocoded = []
        
        for location in locations:
            try:
                geo_location = self.geolocator.geocode(location, timeout=10)
                if geo_location:
                    geocoded.append({
                        "name": location,
                        "latitude": geo_location.latitude,
                        "longitude": geo_location.longitude,
                        "address": geo_location.address
                    })
            except GeocoderTimedOut:
                logger.warning(f"Geocoding timeout for location: {location}")
            except Exception as e:
                logger.error(f"Error geocoding {location}: {e}")
        
        return geocoded
    
    def extract_from_paper(self, paper_data: Dict) -> Dict:
        """Extract entities from paper data"""
        entities = {
            "authors": paper_data.get("authors", []),
            "funding": [],
            "locations": [],
            "organizations": []
        }
        
        # Extract from title and abstract
        text = f"{paper_data.get('title', '')} {paper_data.get('abstract', '')}"
        extracted = self.extract_entities(text)
        
        entities["funding"].extend(extracted.get("FUNDING", []))
        entities["locations"].extend(extracted.get("GPE", []))
        entities["locations"].extend(extracted.get("LOC", []))
        entities["organizations"].extend(extracted.get("ORG", []))
        
        # Geocode locations
        if entities["locations"]:
            entities["geocoded_locations"] = self.geocode_locations(entities["locations"])
        
        return entities