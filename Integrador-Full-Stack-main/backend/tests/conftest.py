
import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel, Session, create_engine
from sqlalchemy import text

from main import app
from app.core.config import settings
from app.core.database import get_session
from app.core.security import hash_password
from app.db import all_models  # noqa: F401 — registra TODAS las tablas en metadata
from app.modules.usuarios.models import Rol, Usuario, UsuarioRol
from app.modules.pedidos.models import EstadoPedido, FormaPago


_BASE = (
    f"postgresql://{settings.postgres_user}:{settings.postgres_password}"
    f"@{settings.postgres_host}:{settings.postgres_port}"
)
_TEST_DB = "test_integrador"
_ADMIN_URL = f"{_BASE}/postgres"
_TEST_URL = f"{_BASE}/{_TEST_DB}"


@pytest.fixture(scope="session")
def engine():
    admin = create_engine(_ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        existe = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": _TEST_DB}
        ).scalar()
        if not existe:
            conn.execute(text(f'CREATE DATABASE "{_TEST_DB}"'))
    admin.dispose()

    eng = create_engine(_TEST_URL)
    yield eng
    eng.dispose()


@pytest.fixture(name="session")
def session_fixture(engine):
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        _seed_minimal(session)
        yield session
    SQLModel.metadata.drop_all(engine)


@pytest.fixture(name="client")
def client_fixture(session: Session):
    def override_get_session():
        yield session

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()



@pytest.fixture(name="client_admin")
def client_admin_fixture(session: Session):
    """Cliente HTTP con cookie de admin ya seteada."""
    def override_get_session():
        yield session

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app, raise_server_exceptions=True) as c:
        resp = c.post("/api/v1/auth/login", json={"email": "admin@test.com", "password": "admin1234"})
        assert resp.status_code == 200, f"Login admin falló: {resp.text}"
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(name="client_user")
def client_user_fixture(session: Session):
    """Cliente HTTP con cookie de usuario CLIENT ya seteada."""
    def override_get_session():
        yield session

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app, raise_server_exceptions=True) as c:
        resp = c.post("/api/v1/auth/login", json={"email": "user@test.com", "password": "user1234"})
        assert resp.status_code == 200, f"Login user falló: {resp.text}"
        yield c
    app.dependency_overrides.clear()



@pytest.fixture(name="is_sqlite")
def is_sqlite_fixture(session: Session) -> bool:
    """Compat: los tests lo usan para saltear casos. Ahora siempre es PostgreSQL."""
    return str(session.get_bind().dialect.name) == "sqlite"



def _seed_minimal(session: Session) -> None:
    # Roles
    for codigo, nombre in [
        ("ADMIN", "Administrador"), ("CLIENT", "Cliente"),
        ("PEDIDOS", "Gestión de pedidos"), ("STOCK", "Gestión de stock"),
    ]:
        if not session.get(Rol, codigo):
            session.add(Rol(codigo=codigo, nombre=nombre))

    estados = [
        ("pendiente", "Pendiente de confirmación", 1, False),
        ("confirmado", "Confirmado", 2, False),
        ("en_prep", "En preparación", 3, False),
        ("entregado", "Entregado", 4, True),
        ("cancelado", "Cancelado", 5, True),
    ]
    for codigo, desc, orden, terminal in estados:
        if not session.get(EstadoPedido, codigo):
            session.add(EstadoPedido(codigo=codigo, descripcion=desc, orden=orden, es_terminal=terminal))


    for codigo, desc in [("EFECTIVO", "Efectivo"), ("MERCADOPAGO", "MercadoPago"), ("TRANSFERENCIA", "Transferencia")]:
        if not session.get(FormaPago, codigo):
            session.add(FormaPago(codigo=codigo, descripcion=desc, habilitado=True))

    admin = Usuario(
        nombre="Admin", apellido="Test", email="admin@test.com",
        hashed_password=hash_password("admin1234"),
    )
    user = Usuario(
        nombre="Usuario", apellido="Test", email="user@test.com",
        hashed_password=hash_password("user1234"),
    )
    session.add(admin)
    session.add(user)
    session.flush()

    session.add(UsuarioRol(usuario_id=admin.id, rol_codigo="ADMIN"))
    session.add(UsuarioRol(usuario_id=user.id, rol_codigo="CLIENT"))
    session.commit()
