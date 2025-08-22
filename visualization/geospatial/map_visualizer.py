# visualization/geospatial/map_visualizer.py
import folium
from folium.plugins import MarkerCluster
from typing import List, Dict
import pandas as pd
import logging

logger = logging.getLogger(__name__)

class MapVisualizer:
    def __init__(self):
        self.default_location = [20, 0]  # Center of world map
        self.default_zoom = 2
    
    def create_research_map(self, research_data: List[Dict]) -> folium.Map:
        """Create a map showing research locations"""
        # Create base map
        research_map = folium.Map(
            location=self.default_location,
            zoom_start=self.default_zoom,
            tiles='OpenStreetMap'
        )
        
        # Create marker cluster
        marker_cluster = MarkerCluster().add_to(research_map)
        
        # Add research locations
        for research in research_data:
            if research.get('latitude') and research.get('longitude'):
                self._add_research_marker(marker_cluster, research)
        
        return research_map
    
    def _add_research_marker(self, map_obj, research: Dict):
        """Add a marker for a research location"""
        popup_content = f"""
        <b>{research.get('title', 'Unknown Title')}</b><br>
        Authors: {', '.join(research.get('authors', []))}<br>
        Institution: {research.get('institution', 'Unknown')}<br>
        Year: {research.get('year', 'Unknown')}
        """
        
        folium.Marker(
            location=[research['latitude'], research['longitude']],
            popup=folium.Popup(popup_content, max_width=300),
            tooltip=research.get('title', 'Research Location'),
            icon=folium.Icon(color='blue', icon='university', prefix='fa')
        ).add_to(map_obj)
    
    def create_topic_heatmap(self, topic_data: List[Dict]) -> folium.Map:
        """Create a heatmap of research topics"""
        heat_map = folium.Map(
            location=self.default_location,
            zoom_start=self.default_zoom
        )
        
        # Prepare heat data
        heat_data = []
        for topic in topic_data:
            if topic.get('latitude') and topic.get('longitude'):
                # Weight by research impact or count
                weight = topic.get('weight', 1)
                heat_data.append([topic['latitude'], topic['longitude'], weight])
        
        # Add heatmap
        from folium.plugins import HeatMap
        HeatMap(heat_data).add_to(heat_map)
        
        return heat_map
    
    def save_map(self, map_obj, filepath: str):
        """Save map to HTML file"""
        try:
            map_obj.save(filepath)
            logger.info(f"Map saved to {filepath}")
        except Exception as e:
            logger.error(f"Error saving map: {e}")