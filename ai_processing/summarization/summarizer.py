# ai_processing/summarization/summarizer.py
from transformers import pipeline, AutoTokenizer, AutoModelForSeq2SeqLM
from typing import List, Dict
import torch
import logging

logger = logging.getLogger(__name__)

class AcademicSummarizer:
    def __init__(self, model_name: str = "facebook/bart-large-cnn"):
        self.device = 0 if torch.cuda.is_available() else -1
        
        try:
            self.tokenizer = AutoTokenizer.from_pretrained(model_name)
            self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name)
            self.summarizer = pipeline(
                "summarization",
                model=self.model,
                tokenizer=self.tokenizer,
                device=self.device
            )
        except Exception as e:
            logger.error(f"Error loading summarization model: {e}")
            self.summarizer = None
    
    def summarize_text(self, text: str, max_length: int = 150, min_length: int = 30) -> str:
        """Summarize a single text"""
        if not self.summarizer or not text.strip():
            return ""
        
        try:
            # Truncate text if it's too long for the model
            if len(text) > 1024:
                text = text[:1024]
            
            summary = self.summarizer(
                text,
                max_length=max_length,
                min_length=min_length,
                do_sample=False
            )
            
            return summary[0]['summary_text']
            
        except Exception as e:
            logger.error(f"Error summarizing text: {e}")
            return ""
    
    def summarize_paper(self, title: str, abstract: str, sections: List[Dict] = None) -> Dict:
        """Generate comprehensive summary of a paper"""
        summary = {
            "title_summary": self.summarize_text(title, max_length=50, min_length=10),
            "abstract_summary": self.summarize_text(abstract),
            "section_summaries": []
        }
        
        # Summarize each section if provided
        if sections:
            for section in sections:
                if section.get('content'):
                    section_summary = self.summarize_text(section['content'])
                    summary["section_summaries"].append({
                        "section_name": section.get('name', ''),
                        "summary": section_summary
                    })
        
        # Generate overall summary
        full_text = f"Title: {title}. Abstract: {abstract}"
        if sections:
            section_texts = " ".join([s.get('content', '') for s in sections if s.get('content')])
            full_text += f" {section_texts}"
        
        summary["overall_summary"] = self.summarize_text(full_text, max_length=200, min_length=50)
        
        return summary