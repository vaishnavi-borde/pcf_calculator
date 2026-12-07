from pydantic import BaseModel
from typing import List, Optional
from app.core.config import settings
import httpx

class SearchResult(BaseModel):
    title: str
    url: str
    content: str
    score: float
    published_date: Optional[str] = None

class TavilySearchAdapter:
    def __init__(self):
        self.api_key = settings.TAVILY_API_KEY
    
    def _is_mocked(self) -> bool:
        return not self.api_key

    def search(self, query: str, max_results: int = 5) -> List[SearchResult]:
        if self._is_mocked():
            # Mock behavior
            return [
                SearchResult(
                    title=f"Mocked Result for: {query}",
                    url="https://example.com/mocked-result",
                    content=f"This is a mocked result since TAVILY_API_KEY is not configured.",
                    score=0.99
                )
            ]
        
        # Real implementation using httpx (if key was present)
        # We would make the post request to https://api.tavily.com/search
        raise NotImplementedError("Live Tavily search requires implementation")
