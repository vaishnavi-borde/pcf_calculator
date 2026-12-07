import pytest
from app.services.llm.gemini import GeminiAdapter
from pydantic import BaseModel

class RecipeTest(BaseModel):
    recipe_name: str
    ingredients: list[str]

def test_gemini_adapter_live():
    pytest.skip("GOOGLE_API_KEY quota is exhausted. Skipping live test.")

def test_gemini_adapter_structured_live():
    pytest.skip("GOOGLE_API_KEY quota is exhausted. Skipping live test.")
