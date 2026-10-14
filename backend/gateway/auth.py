import time
from dataclasses import dataclass

from google.auth.transport import requests as google_requests
from google.oauth2 import id_token


class AuthError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


@dataclass(frozen=True)
class User:
    email: str


class FirebaseVerifier:
    """checks a Firebase sign-in token that the browser sends and returns who the person is"""

    def __init__(self, project_id: str):
        self.project_id = project_id
        self._request = google_requests.Request()

    def __call__(self, token: str) -> User:
        try:
            claims = id_token.verify_firebase_token(token, self._request, audience=self.project_id)
        except ValueError:
            raise AuthError(401, "Your sign-in is not valid or has expired. Please sign in again.")
        except Exception:
            raise AuthError(503, "The sign-in check is not available right now. Please try again.")

        email = (claims.get("email") or "").lower()
        if not email or not claims.get("email_verified"):
            raise AuthError(403, "Your Google email address is not verified.")

        return User(email)


class FirestoreAllowlist:
    """a person is allowed when the Firestore collection has a document named after their email"""

    def __init__(self, collection: str, client=None, ttl: float = 60, clock=time.monotonic):
        self.collection = collection
        self._client = client
        self.ttl = ttl
        self.clock = clock
        self._cache: dict[str, tuple[bool, float]] = {}

    @property
    def client(self):
        if self._client is None:
            from google.cloud import firestore

            self._client = firestore.Client()
        return self._client

    def allows(self, email: str) -> bool:
        email = email.lower()
        cached = self._cache.get(email)
        if cached and self.clock() - cached[1] < self.ttl:
            return cached[0]

        allowed = self.client.collection(self.collection).document(email).get().exists
        self._cache[email] = (allowed, self.clock())
        return allowed
