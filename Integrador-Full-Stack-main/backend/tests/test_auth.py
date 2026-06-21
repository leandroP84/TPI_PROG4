
import pytest
from fastapi.testclient import TestClient


def test_registro_exitoso(client: TestClient):
    resp = client.post("/api/v1/auth/registro", json={
        "nombre": "Nuevo", "apellido": "Usuario",
        "email": "nuevo@test.com", "password": "nuevo1234",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == "nuevo@test.com"
    assert "CLIENT" in data["roles"]


def test_registro_email_duplicado(client: TestClient):
    payload = {"nombre": "X", "email": "dup@test.com", "password": "dup12345"}
    client.post("/api/v1/auth/registro", json=payload)
    resp = client.post("/api/v1/auth/registro", json=payload)
    assert resp.status_code == 409


def test_registro_password_corta(client: TestClient):
    resp = client.post("/api/v1/auth/registro", json={
        "nombre": "X", "email": "short@test.com", "password": "abc",
    })
    assert resp.status_code == 422



def test_login_exitoso(client: TestClient):
    resp = client.post("/api/v1/auth/login", json={
        "email": "admin@test.com", "password": "admin1234",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["email"] == "admin@test.com"
    assert "ADMIN" in data["roles"]
    assert "access_token" in client.cookies


def test_login_credenciales_invalidas(client: TestClient):
    resp = client.post("/api/v1/auth/login", json={
        "email": "admin@test.com", "password": "wrong",
    })
    assert resp.status_code == 401


def test_login_usuario_inexistente(client: TestClient):
    resp = client.post("/api/v1/auth/login", json={
        "email": "noexiste@test.com", "password": "noexiste123",
    })
    assert resp.status_code == 401



def test_me_autenticado(client_admin: TestClient):
    resp = client_admin.get("/api/v1/auth/me")
    assert resp.status_code == 200
    assert resp.json()["email"] == "admin@test.com"


def test_me_sin_autenticar(client: TestClient):
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401



def test_logout(client: TestClient):
    client.post("/api/v1/auth/login", json={"email": "user@test.com", "password": "user1234"})
    resp = client.post("/api/v1/auth/logout")
    assert resp.status_code == 204
    # después del logout, /me debe devolver 401
    resp2 = client.get("/api/v1/auth/me")
    assert resp2.status_code == 401


def test_ruta_admin_sin_rol(client_user: TestClient):
    resp = client_user.get("/api/v1/auth/admin/usuarios")
    assert resp.status_code == 403


def test_ruta_admin_con_rol(client_admin: TestClient):
    resp = client_admin.get("/api/v1/auth/admin/usuarios")
    assert resp.status_code == 200
    emails = [u["email"] for u in resp.json()]
    assert "admin@test.com" in emails
