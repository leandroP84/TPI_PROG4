import io
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient

def test_upload_sin_autenticacion(client: TestClient):
    resp = client.post(
        "/api/v1/uploads/imagen",
        files={"file": ("test.jpg", b"fake-image-data", "image/jpeg")},
    )
    assert resp.status_code == 401


def test_upload_como_usuario_cliente(client_user: TestClient):
    resp = client_user.post(
        "/api/v1/uploads/imagen",
        files={"file": ("test.jpg", b"fake-image-data", "image/jpeg")},
    )
    assert resp.status_code == 403


def test_upload_como_admin_exitoso(client_admin: TestClient):
    mock_result = {
        "url": "https://res.cloudinary.com/demo/image/upload/food_store/test123.jpg",
        "public_id": "food_store/test123",
    }
    with patch(
        "app.modules.uploads.service.UploadsService.upload",
        new_callable=AsyncMock,
        return_value=mock_result,
    ):
        resp = client_admin.post(
            "/api/v1/uploads/imagen",
            files={"file": ("product.jpg", b"fake-image-data", "image/jpeg")},
        )
    assert resp.status_code == 201
    data = resp.json()
    assert "url" in data
    assert "public_id" in data
    assert data["public_id"] == "food_store/test123"


def test_delete_sin_autenticacion(client: TestClient):
    resp = client.delete("/api/v1/uploads/imagen/food_store/test123")
    assert resp.status_code == 401


def test_delete_como_usuario_cliente(client_user: TestClient):
    resp = client_user.delete("/api/v1/uploads/imagen/food_store/test123")
    assert resp.status_code == 403


def test_delete_como_admin_exitoso(client_admin: TestClient):
    with patch(
        "app.modules.uploads.service.UploadsService.destroy",
        return_value=None,
    ):
        resp = client_admin.delete("/api/v1/uploads/imagen/food_store/test123")
    assert resp.status_code == 204


def test_delete_public_id_con_subcarpeta(client_admin: TestClient):
    with patch(
        "app.modules.uploads.service.UploadsService.destroy",
        return_value=None,
    ):
        resp = client_admin.delete("/api/v1/uploads/imagen/food_store/subfolder/img_001")
    assert resp.status_code == 204
