import pytest


@pytest.fixture
def post(client):
    def request(endpoint, payload):
        return client.post(f"/api/v1/auth/{endpoint}", payload, content_type="application/json")

    return request


@pytest.fixture
def bearer():
    def headers(token):
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    return headers
