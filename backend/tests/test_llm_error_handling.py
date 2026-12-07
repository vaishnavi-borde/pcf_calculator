import pytest
from unittest.mock import patch, MagicMock
from app.services.llm.gemini import (
    GeminiAdapter, 
    GeminiServiceError, 
    GeminiQuotaExceededError, 
    GeminiAuthenticationError
)
from app.services.lifecycle.models import ProductClassification
from pydantic import ValidationError
from google.genai.errors import APIError

def test_gemini_api_error_429(caplog):
    # Test HTTP 429 Rate Limit
    adapter = GeminiAdapter()
    adapter.api_key = "fake-key"
    mock_client = MagicMock()
    class MockAPIError(APIError):
        def __init__(self, message, code):
            self.message = message
            self.code = code
            super(Exception, self).__init__(message)

    mock_error = MockAPIError("Quota exceeded", 429)
    mock_client.models.generate_content.side_effect = mock_error
    adapter.client = mock_client
    
    with caplog.at_level("ERROR"):
        with pytest.raises(GeminiQuotaExceededError):
            adapter.generate_structured("prompt", ProductClassification)
    
    assert "Gemini API Quota/Rate Limit Exceeded (429)" in caplog.text

def test_gemini_api_error_503(caplog):
    # Test HTTP 503 Service Unavailable
    adapter = GeminiAdapter()
    adapter.api_key = "fake-key"
    mock_client = MagicMock()
    class MockAPIError(APIError):
        def __init__(self, message, code):
            self.message = message
            self.code = code
            super(Exception, self).__init__(message)
            
    mock_error = MockAPIError("Service Unavailable", 503)
    mock_client.models.generate_content.side_effect = mock_error
    adapter.client = mock_client
    
    with caplog.at_level("ERROR"):
        with pytest.raises(GeminiServiceError):
            adapter.generate_structured("prompt", ProductClassification)
    
    assert "Gemini API Service Unavailable (503)" in caplog.text

def test_gemini_api_error_invalid_credentials(caplog):
    # Test HTTP 403 Auth error
    adapter = GeminiAdapter()
    adapter.api_key = "fake-key"
    mock_client = MagicMock()
    class MockAPIError(APIError):
        def __init__(self, message, code):
            self.message = message
            self.code = code
            super(Exception, self).__init__(message)
            
    mock_error = MockAPIError("Invalid API Key", 403)
    mock_client.models.generate_content.side_effect = mock_error
    adapter.client = mock_client
    
    with caplog.at_level("ERROR"):
        with pytest.raises(GeminiAuthenticationError):
            adapter.generate_structured("prompt", ProductClassification)
    
    assert "Gemini API Authentication/Authorization Error (403)" in caplog.text

def test_pydantic_validation_error_handling(caplog):
    # Test Pydantic validation error parsing
    adapter = GeminiAdapter()
    adapter.api_key = "fake-key"
    mock_client = MagicMock()
    
    # Return invalid JSON missing required fields
    class MockResponse:
        text = '{"product_name": "Test"}' # Missing required fields
        
    mock_client.models.generate_content.return_value = MockResponse()
    adapter.client = mock_client
    
    with caplog.at_level("ERROR"):
        with pytest.raises(GeminiServiceError):
            adapter.generate_structured("prompt", ProductClassification)
    
    assert "Structured Output Validation Error" in caplog.text
