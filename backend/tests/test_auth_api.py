import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.auth_service import hash_password, verify_password
from app.services.vault import SecretVault

PASSWORD = "correct-horse-battery"
PROTECTED = ["/api/runs", "/api/stats", "/api/personas", "/api/system", "/api/auth/me",
             "/api/runs/x", "/api/runs/x/report/functionality.pdf", "/api/artifacts/x/scan/P01.webp"]


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as test_client:
        test_client.app.state.container.auth.create_or_reset_user("admin", PASSWORD)
        yield test_client


def sign_in(client):
    reply = client.post("/api/auth/login", json={"username": "admin", "password": PASSWORD})
    assert reply.status_code == 200
    return reply.json()


def test_passwords_are_hashed_with_a_random_salt():
    first, second = hash_password(PASSWORD), hash_password(PASSWORD)
    assert PASSWORD not in first and first != second
    assert verify_password(PASSWORD, first) and not verify_password("wrong", first)


@pytest.mark.parametrize("path", PROTECTED)
def test_data_needs_a_session(client, path):
    assert client.get(path).status_code == 401
    assert client.get(path, headers={"Authorization": "Bearer made-up"}).status_code == 401


def test_sign_in_out_and_media_token_scope(client):
    session = sign_in(client)
    auth = {"Authorization": f"Bearer {session['token']}"}
    assert client.get("/api/auth/me", headers=auth).json() == {"username": "admin"}
    assert client.get("/api/stats", headers=auth).json()["totals"]["runs"] == 0
    # the image token reads screenshots only
    assert client.get(f"/api/artifacts/x/a.webp?media={session['media_token']}").status_code == 404
    assert client.get(f"/api/runs?media={session['media_token']}").status_code == 401
    assert client.get("/api/runs", headers={"Authorization": f"Bearer {session['media_token']}"}).status_code == 401
    client.post("/api/auth/logout", headers=auth)
    assert client.get("/api/runs", headers=auth).status_code == 401


def test_repeated_failures_are_locked_even_with_the_right_password(client):
    bad = {"username": "admin", "password": "nope-nope-nope"}
    assert [client.post("/api/auth/login", json=bad).status_code for _ in range(5)] == [401] * 5
    assert client.post("/api/auth/login", json={"username": "admin", "password": PASSWORD}).status_code == 429


def test_unknown_user_gets_the_same_answer(client):
    a = client.post("/api/auth/login", json={"username": "ghost", "password": "x"}).json()
    b = client.post("/api/auth/login", json={"username": "admin", "password": "x"}).json()
    assert a == b


def test_weak_passwords_are_refused(client):
    with pytest.raises(Exception, match="at least 10"):
        client.app.state.container.auth.create_or_reset_user("someone", "short")


def test_api_errors_never_echo_secrets_and_cors_is_limited(client):
    auth = {"Authorization": f"Bearer {sign_in(client)['token']}"}
    blocked = client.post("/api/runs", headers=auth, json={"url": "http://169.254.169.254/"})
    assert blocked.json()["error"]["code"] == "unsafe_target"
    invalid = client.post("/api/runs", headers=auth, json={"url": "nope", "test_data": {"password": 12345}})
    assert invalid.status_code == 422 and "12345" not in invalid.text
    preflight = client.options("/api/runs", headers={"Origin": "http://evil.example",
                                                    "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in preflight.headers


def test_site_credentials_are_encrypted(tmp_path):
    vault = SecretVault(tmp_path)
    sealed = vault.seal({"password": "secret_sauce"})
    assert "secret_sauce" not in sealed and vault.open(sealed) == {"password": "secret_sauce"}
    assert (tmp_path / "secret.key").stat().st_mode & 0o077 == 0
