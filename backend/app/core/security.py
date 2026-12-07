import firebase_admin
from firebase_admin import credentials, auth
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.core.config import settings
import json

# Initialize Firebase Admin
if not firebase_admin._apps:
    if settings.FIREBASE_SERVICE_ACCOUNT_JSON:
        try:
            cred_dict = json.loads(settings.FIREBASE_SERVICE_ACCOUNT_JSON)
            cred = credentials.Certificate(cred_dict)
            firebase_admin.initialize_app(cred)
        except Exception as e:
            print(f"Error initializing Firebase with JSON: {e}")
            from google.auth.credentials import AnonymousCredentials
            options = {"projectId": settings.FIREBASE_PROJECT_ID} if settings.FIREBASE_PROJECT_ID else None
            firebase_admin.initialize_app(credential=AnonymousCredentials(), options=options)
    else:
        from google.auth.credentials import AnonymousCredentials
        options = {"projectId": settings.FIREBASE_PROJECT_ID} if settings.FIREBASE_PROJECT_ID else None
        firebase_admin.initialize_app(credential=AnonymousCredentials(), options=options)

security = HTTPBearer(auto_error=False)

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if settings.TESTING_AUTH_BYPASS:
        # Mock user for testing if bypass is true
        return {"uid": "test_user_123", "email": "test@example.com"}

    if not credentials:
        if settings.ENV == "development":
            return {"uid": "test_user_123", "email": "test@example.com"}
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing"
        )

    token = credentials.credentials
    if settings.ENV == "development" and token in ("dev-test-token", "test_token", "test", "mock"):
        return {"uid": "test_user_123", "email": "test@example.com"}

    try:
        decoded_token = auth.verify_id_token(token)
        return decoded_token
    except Exception as e:
        if settings.ENV == "development":
            return {"uid": "test_user_123", "email": "test@example.com"}
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid authentication credentials: {str(e)}"
        )
