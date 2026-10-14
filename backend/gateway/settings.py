import os

FIREBASE_PROJECT_ID = os.getenv("FIREBASE_PROJECT_ID", "risklens-498721")
API_URL = os.getenv("API_URL", "https://risklens-api-935079797801.europe-west1.run.app")
ALLOWED_USERS_COLLECTION = os.getenv("ALLOWED_USERS_COLLECTION", "allowed_users")
STATIC_DIR = os.getenv("STATIC_DIR", "static")
