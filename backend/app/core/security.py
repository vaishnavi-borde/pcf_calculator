import firebase_admin
from firebase_admin import credentials, auth
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.core.config import settings
import json
import os
import logging

logger = logging.getLogger(__name__)

_resolved_project_id = (
    settings.FIREBASE_PROJECT_ID
    or os.getenv("GOOGLE_CLOUD_PROJECT", "")
    or os.getenv("NEXT_PUBLIC_FIREBASE_PROJECT_ID", "")
).strip()
_firebase_missing_project_id = False

# Initialize Firebase Admin
if not firebase_admin._apps:
    if settings.FIREBASE_SERVICE_ACCOUNT_JSON:
        try:
            cred_dict = json.loads(settings.FIREBASE_SERVICE_ACCOUNT_JSON)
            cred = credentials.Certificate(cred_dict)
            firebase_admin.initialize_app(cred)
        except Exception as e:
            logger.error(f"Error initializing Firebase with JSON: {e}")
            from google.auth.credentials import AnonymousCredentials
            options = {"projectId": _resolved_project_id} if _resolved_project_id else None
            _firebase_missing_project_id = not bool(_resolved_project_id)
            firebase_admin.initialize_app(credential=AnonymousCredentials(), options=options)
    else:
        from google.auth.credentials import AnonymousCredentials
        options = {"projectId": _resolved_project_id} if _resolved_project_id else None
        _firebase_missing_project_id = not bool(_resolved_project_id)
        if _firebase_missing_project_id and settings.ENV != "development":
            logger.warning("FIREBASE_SERVICE_ACCOUNT_JSON and FIREBASE_PROJECT_ID are both unset; Firebase ID token verification will fail in production.")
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
        detail_msg = f"Invalid authentication credentials: {str(e)}"
        if _firebase_missing_project_id:
            detail_msg = (
                "Server Firebase Admin is missing project configuration. "
                "Set FIREBASE_PROJECT_ID (or FIREBASE_SERVICE_ACCOUNT_JSON) in Vercel Environment Variables."
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail_msg,
        )
