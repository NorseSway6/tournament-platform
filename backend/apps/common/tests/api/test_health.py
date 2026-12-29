import pytest


@pytest.mark.asyncio
async def test_liveness_asgi(asgi_client):
    response = await asgi_client.get("/api/v1/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.django_db
def test_readiness(client):
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_readiness_returns_service_unavailable_when_database_is_down(client, unavailable_database):
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "code": "service_unavailable",
        "message": "Database is unavailable",
        "problems": None,
    }
