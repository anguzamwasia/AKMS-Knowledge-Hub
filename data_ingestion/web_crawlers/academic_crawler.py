# data_ingestion/web_crawlers/academic_crawler.py
import scrapy
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings
from typing import List, Dict
import json
import logging

logger = logging.getLogger(__name__)

class AcademicPaperSpider(scrapy.Spider):
    name = "academic_papers"
    
    def __init__(self, start_urls: List[str] = None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.start_urls = start_urls or [
            'https://arxiv.org/list/cs.AI/recent',
            'https://arxiv.org/list/cs.LG/recent'
        ]
    
    def parse(self, response):
        # Extract paper links from arXiv
        if 'arxiv.org' in response.url:
            for paper in response.css('dt'):
                paper_url = paper.css('a[title="Abstract"]::attr(href)').get()
                if paper_url:
                    yield response.follow(paper_url, self.parse_arxiv_paper)
        
        # Add parsing logic for other academic sites
        
    def parse_arxiv_paper(self, response):
        title = response.css('h1.title::text').get('').replace('Title:', '').strip()
        authors = response.css('div.authors a::text').getall()
        abstract = response.css('blockquote.abstract::text').get('').replace('Abstract:', '').strip()
        pdf_url = response.css('a[title="Download PDF"]::attr(href)').get()
        
        if pdf_url:
            pdf_url = response.urljoin(pdf_url)
        
        yield {
            'title': title,
            'authors': authors,
            'abstract': abstract,
            'pdf_url': pdf_url,
            'source': 'arxiv',
            'source_url': response.url
        }

def run_crawler(start_urls: List[str] = None):
    settings = get_project_settings()
    settings.update({
        'FEEDS': {
            'papers.json': {'format': 'json', 'overwrite': True}
        },
        'ROBOTSTXT_OBEY': True,
        'DOWNLOAD_DELAY': 1,  # Be polite
        'CONCURRENT_REQUESTS': 1
    })
    
    process = CrawlerProcess(settings)
    process.crawl(AcademicPaperSpider, start_urls=start_urls)
    process.start()