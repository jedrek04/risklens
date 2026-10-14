import httpx
import pytest
from fastapi.testclient import TestClient

from backend.gateway import auth, proxy
from backend.gateway.app import create_app
from backend.gateway.auth import AuthError, FirebaseVerifier, FirestoreAllowlist, User
from backend.gateway.proxy import ServiceToken, Upstream

GOOD = {"Authorization": "Bearer user-token"}


class FakeAllowlist:
    def __init__(self, emails):
        self.emails = set(emails)
        self.calls = 0

    def allows(self, email):
        self.calls += 1
        return email in self.emails


def verify_ok(token):
    if token != "user-token":
        raise AuthError(401, "Your sign-in is not valid or has expired. Please sign in again.")
    return User("jedrek@example.com")


class Gateway:
    def __init__(self, handler=None, emails=("jedrek@example.com",), verify=verify_ok, static_dir=None):
        self.seen = []

        def default(request):
            self.seen.append(request)
            return httpx.Response(200, json={"ok": True})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler or default))
        self.allowlist = FakeAllowlist(emails)
        upstream = Upstream("https://api.example", lambda: "service-token", client)
        self.client = TestClient(create_app(verify, self.allowlist, upstream, static_dir))


def test_status_is_open():
    assert Gateway().client.get("/status").json() == {"status": "ok"}


def test_no_docs_page_is_exposed():
    g = Gateway()

    assert g.client.get("/docs").status_code == 404
    assert g.client.get("/openapi.json").status_code == 404


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Basic abc"}, {"Authorization": "Bearer "}])
def test_missing_sign_in_is_401(headers):
    g = Gateway()

    r = g.client.get("/api/me", headers=headers)

    assert r.status_code == 401 and g.seen == []


def test_invalid_token_is_401_and_nothing_is_forwarded():
    g = Gateway()

    r = g.client.post("/api/risk/portfolio", headers={"Authorization": "Bearer forged"}, json={})

    assert r.status_code == 401 and g.seen == [] and g.allowlist.calls == 0


def test_unverified_email_is_403():
    def verify(token):
        raise AuthError(403, "Your Google email address is not verified.")

    g = Gateway(verify=verify)

    assert g.client.get("/api/me", headers=GOOD).status_code == 403


def test_person_who_is_not_on_the_list_is_403_and_nothing_is_forwarded():
    g = Gateway(emails=("someone.else@example.com",))

    r = g.client.post("/api/risk/portfolio", headers=GOOD, json={"portfolio": []})

    assert r.status_code == 403
    assert "access list" in r.json()["detail"]
    assert g.seen == []


def test_allowed_person_gets_their_email_back():
    assert Gateway().client.get("/api/me", headers=GOOD).json() == {"email": "jedrek@example.com"}


def test_allowed_request_is_forwarded_with_the_service_identity_not_the_user_token():
    g = Gateway()

    r = g.client.post("/api/risk/portfolio?x=1", headers=GOOD, json={"portfolio": [1]})

    assert r.status_code == 200 and r.json() == {"ok": True}
    sent = g.seen[0]
    assert str(sent.url) == "https://api.example/risk/portfolio?x=1"
    assert sent.headers["authorization"] == "Bearer service-token"
    assert "user-token" not in str(sent.headers)
    assert sent.headers["content-type"] == "application/json"
    assert b'"portfolio"' in sent.content


def test_upstream_errors_reach_the_frontend_unchanged():
    g = Gateway(handler=lambda request: httpx.Response(400, json={"detail": "No data for ticker(s): ZZZ"}))

    r = g.client.post("/api/risk/portfolio", headers=GOOD, json={})

    assert r.status_code == 400 and r.json() == {"detail": "No data for ticker(s): ZZZ"}


def test_unreachable_api_is_502():
    def down(request):
        raise httpx.ConnectError("boom")

    r = Gateway(handler=down).client.post("/api/risk/portfolio", headers=GOOD, json={})

    assert r.status_code == 502


@pytest.mark.parametrize("path", ["/api/admin", "/api/openapi.json", "/api/risklens", "/api/../secret"])
def test_only_the_known_api_paths_are_forwarded(path):
    g = Gateway()

    assert g.client.get(path, headers=GOOD).status_code == 404 and g.seen == []


def test_health_of_the_api_can_be_reached():
    assert Gateway().client.get("/api/health", headers=GOOD).status_code == 200


def test_huge_requests_are_refused():
    g = Gateway()

    r = g.client.post("/api/risk/report", headers=GOOD, content=b"x" * 1_000_001)

    assert r.status_code == 413 and g.seen == []


def test_serves_the_website_files(tmp_path):
    (tmp_path / "index.html").write_text("<h1>RiskLens</h1>")

    g = Gateway(static_dir=str(tmp_path))

    assert "RiskLens" in g.client.get("/").text
    assert g.client.get("/api/me").status_code == 401


class FakeFirestore:
    def __init__(self, emails):
        self.emails, self.reads, self.last = set(emails), 0, None

    def collection(self, name):
        self.name = name
        return self

    def document(self, doc_id):
        self.last = doc_id
        return self

    def get(self):
        self.reads += 1
        return type("Doc", (), {"exists": self.last in self.emails})()


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def test_allowlist_reads_the_document_named_after_the_lowercase_email():
    db = FakeFirestore({"jedrek@example.com"})
    allowlist = FirestoreAllowlist("allowed_users", client=db)

    assert allowlist.allows("Jedrek@Example.com") is True
    assert allowlist.allows("nobody@example.com") is False
    assert db.name == "allowed_users"


def test_allowlist_remembers_answers_briefly_so_firestore_is_not_hit_every_call():
    db, clock = FakeFirestore({"a@x.com"}), Clock()
    allowlist = FirestoreAllowlist("allowed_users", client=db, ttl=60, clock=clock)

    allowlist.allows("a@x.com")
    allowlist.allows("a@x.com")
    allowlist.allows("b@x.com")
    allowlist.allows("b@x.com")
    assert db.reads == 2

    clock.now = 61
    allowlist.allows("a@x.com")
    assert db.reads == 3


def test_service_token_is_fetched_once_per_hour():
    clock, fetched = Clock(), []
    token = ServiceToken("https://api.example", fetch=lambda audience: fetched.append(audience) or f"t{len(fetched)}", ttl=100, clock=clock)

    assert token() == "t1" and token() == "t1"
    clock.now = 101
    assert token() == "t2"
    assert fetched == ["https://api.example", "https://api.example"]


class TestFirebaseVerifier:
    def verify(self, monkeypatch, result=None, error=None):
        def fake(token, request, audience=None):
            assert audience == "my-project"
            if error:
                raise error
            return result

        monkeypatch.setattr(auth.id_token, "verify_firebase_token", fake)
        return FirebaseVerifier("my-project")("token")

    def test_returns_the_lowercase_email_of_a_valid_token(self, monkeypatch):
        user = self.verify(monkeypatch, {"email": "Jedrek@Example.com", "email_verified": True})

        assert user == User("jedrek@example.com")

    def test_rejects_forged_or_expired_tokens(self, monkeypatch):
        with pytest.raises(AuthError) as e:
            self.verify(monkeypatch, error=ValueError("bad signature"))

        assert e.value.status == 401

    def test_rejects_unverified_emails(self, monkeypatch):
        with pytest.raises(AuthError) as e:
            self.verify(monkeypatch, {"email": "a@x.com", "email_verified": False})

        assert e.value.status == 403

    def test_rejects_tokens_without_an_email(self, monkeypatch):
        with pytest.raises(AuthError) as e:
            self.verify(monkeypatch, {"email_verified": True})

        assert e.value.status == 403

    def test_a_broken_google_certificate_fetch_is_a_503_not_a_login(self, monkeypatch):
        with pytest.raises(AuthError) as e:
            self.verify(monkeypatch, error=RuntimeError("network down"))

        assert e.value.status == 503
