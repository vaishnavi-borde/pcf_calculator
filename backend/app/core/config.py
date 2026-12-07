import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "PCF AI Consultant Platform"
    ENV: str = "development"
    DEBUG: bool = True
    DATABASE_URL: str
    FIREBASE_SERVICE_ACCOUNT_JSON: str = ""
    FIREBASE_PROJECT_ID: str = ""
    TESTING_AUTH_BYPASS: bool = True
    GOOGLE_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.1-flash-lite"
    GEMINI_FALLBACK_MODELS: list[str] = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
    TAVILY_API_KEY: str = ""
    SECRET_KEY: str = "supersecret"
    CORS_ORIGINS: str = "http://localhost:3000"
    ALLOW_MOCK_FACTORS: bool = True
    ALLOW_MOCK_LLM: bool = False

    model_config = {
        "env_file": os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), ".env.backend.secret"),
        "env_file_encoding": "utf-8",
        "extra": "ignore"
    }

settings = Settings()
