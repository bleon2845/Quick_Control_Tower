import pytest

from services.automations.mail.graph_client import (
    GraphAuthError,
    GraphConfig,
    GraphMailClient,
)

CONFIG = GraphConfig(
    tenant_id="tenant", client_id="client", client_secret="secret", mailbox="docs@example.com"
)


class FakeResponse:
    def __init__(self, status_code, payload, headers=None):
        self.status_code = status_code
        self._payload = payload
        self.headers = headers or {}

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return self.responses.pop(0)


def _token(value="abc", expires_in=3600):
    return FakeResponse(200, {"access_token": value, "expires_in": expires_in})


def _client(responses, now=None):
    clock_value = [0.0] if now is None else now
    session = FakeSession(responses)
    client = GraphMailClient(
        CONFIG, session=session, clock=lambda: clock_value[0], sleep=lambda _s: None
    )
    return client, session, clock_value


def test_token_uses_client_credentials_and_is_cached():
    client, session, _ = _client([_token()])
    assert client.get_access_token() == "abc"
    assert client.get_access_token() == "abc"
    assert len(session.calls) == 1
    method, url, kwargs = session.calls[0]
    assert method == "POST"
    assert "/tenant/oauth2/v2.0/token" in url
    assert kwargs["data"]["grant_type"] == "client_credentials"
    assert kwargs["data"]["scope"] == "https://graph.microsoft.com/.default"


def test_token_refreshes_before_expiry():
    client, session, clock = _client([_token("one", 3600), _token("two", 3600)])
    assert client.get_access_token() == "one"
    clock[0] = 3600 - 60  # dentro del margen de renovación
    assert client.get_access_token() == "two"
    assert len(session.calls) == 2


def test_rejected_credentials_raise_auth_error():
    client, _, _ = _client(
        [FakeResponse(401, {"error": "invalid_client", "error_description": "bad secret\r\nTrace"})]
    )
    with pytest.raises(GraphAuthError, match="invalid_client bad secret"):
        client.get_access_token()


def test_inbox_summary_reads_configured_mailbox():
    inbox = {"displayName": "Inbox", "totalItemCount": 5, "unreadItemCount": 2}
    client, session, _ = _client([_token(), FakeResponse(200, inbox)])
    assert client.get_inbox_summary() == inbox
    method, url, kwargs = session.calls[1]
    assert method == "GET"
    assert url.endswith("/users/docs@example.com/mailFolders/inbox")
    assert kwargs["headers"]["Authorization"] == "Bearer abc"


def test_forbidden_mailbox_raises_auth_error():
    denied = FakeResponse(403, {"error": {"code": "ErrorAccessDenied", "message": "Denied"}})
    client, _, _ = _client([_token(), denied])
    with pytest.raises(GraphAuthError, match="ErrorAccessDenied"):
        client.get_inbox_summary()


def test_retries_on_throttling():
    throttled = FakeResponse(429, {}, headers={"Retry-After": "1"})
    client, session, _ = _client([_token(), throttled, FakeResponse(200, {"displayName": "Inbox"})])
    assert client.get_inbox_summary()["displayName"] == "Inbox"
    assert len(session.calls) == 3


def test_missing_env_vars(monkeypatch):
    for key in ("MS_GRAPH_TENANT_ID", "MS_GRAPH_CLIENT_ID", "MS_GRAPH_CLIENT_SECRET"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(
        "services.automations.mail.graph_client.get_config_value", lambda *_a, **_k: None
    )
    with pytest.raises(GraphAuthError, match="MS_GRAPH_CLIENT_SECRET"):
        GraphConfig.from_env()


def test_iter_items_follows_next_link():
    next_url = "https://graph.microsoft.com/v1.0/users/x/messages?$skip=2"
    page1 = FakeResponse(200, {"value": [{"id": 1}, {"id": 2}], "@odata.nextLink": next_url})
    page2 = FakeResponse(200, {"value": [{"id": 3}]})
    client, session, _ = _client([_token(), page1, page2])
    assert [item["id"] for item in client.iter_items("users/x/messages")] == [1, 2, 3]
    assert session.calls[2][1] == next_url


def test_get_rejects_non_graph_urls():
    client, _, _ = _client([])
    with pytest.raises(ValueError):
        client.get("https://evil.example.com/steal")
