# Food Store — TPI PROG4

Sistema de e-commerce de comidas con panel de administración, carrito, pagos con Mercado Pago y seguimiento de pedidos en tiempo real vía WebSocket.

🎥 **Video demo:** [https://youtu.be/KsrrzRTlhdw](https://youtu.be/KsrrzRTlhdw)

**Stack:** FastAPI · SQLModel · PostgreSQL · React + TypeScript · Zustand · TanStack Query · Tailwind · WebSocket · Cloudinary · Mercado Pago · Docker Compose

> El esquema de base se crea automáticamente al arrancar el backend con `SQLModel.metadata.create_all()`. El proyecto **no usa Alembic** ni migraciones versionadas: cualquier cambio de modelo requiere borrar el volumen (`docker compose down -v`) para que el seed se vuelva a aplicar.

---

## Requisitos previos

| Herramienta | Versión mínima | Para qué |
|---|---|---|
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) | 24+ | Levantar todos los servicios |
| [Docker Compose](https://docs.docker.com/compose/) | v2 (incluido en Docker Desktop) | Orquestación |
| Git | cualquiera | Clonar el repo |

> Si querés correr el proyecto **sin Docker** necesitás además Python 3.12, Node.js 20 y PostgreSQL 16 instalados localmente.

---

## Configuración inicial

### 1. Clonar el repositorio

```bash
git clone <url-del-repo>
cd Integrador-Full-Stack
```

### 2. Crear el archivo `.env`

Copiá el archivo de ejemplo y completá los valores:

```bash
cp .env.example .env
```

Abrí `.env` y editá al menos estas variables:

```env
# Cambiá esto por una clave generada de forma segura
SECRET_KEY=cambia_esta_secret_key_por_una_segura

# Si usás Mercado Pago (requerido para el flujo de pagos)
MERCADOPAGO_ACCESS_TOKEN=tu_access_token_de_mp_sandbox

# Si usás Cloudinary (requerido para subir imágenes de productos)
CLOUDINARY_CLOUD_NAME=tu_cloud_name
CLOUDINARY_API_KEY=tu_api_key
CLOUDINARY_API_SECRET=tu_api_secret
```

Para generar una `SECRET_KEY` segura:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

---

## Levantar el proyecto con Docker

```bash
docker compose up --build
```

La primera vez tarda unos minutos mientras descarga imágenes y construye los contenedores.

Una vez levantado tenés disponible:

| Servicio | URL |
|---|---|
| Frontend (React) | http://localhost:5173 |
| Backend (FastAPI) | http://localhost:8001 |
| Documentación API (Swagger) | http://localhost:8001/docs |
| Base de datos (PostgreSQL) | localhost:5434 |

> Los contenedores se llaman `integrador_frontend`, `integrador_backend` e `integrador_db`. El backend escucha en el `8000` dentro del contenedor y se mapea al `8001` del host; la base, del `5432` interno al `5434` del host (definido en `docker-compose.yml`).

> El backend corre el seed automáticamente al arrancar: crea los roles, estados de pedido, formas de pago y un usuario administrador por defecto.

### Detener el proyecto

```bash
docker compose down
```

Para eliminar también los datos de la base (reset completo):

```bash
docker compose down -v
```

---

## Usuarios por defecto del seed

El seed crea automáticamente un usuario por cada rol del sistema RBAC:

| Rol | Email | Contraseña |
|---|---|---|
| ADMIN | `admin@admin.com` | `admin1234` |
| STOCK | `stock@admin.com` | `stock1234` |
| PEDIDOS | `pedidos@admin.com` | `pedidos1234` |
| CLIENT | `cliente@admin.com` | `cliente1234` |

> Cambiá las contraseñas antes de cualquier despliegue a producción.

---

## Correr sin Docker (desarrollo local)

### Backend

```bash
cd backendProg4

# Crear entorno virtual
python -m venv venv
source venv/bin/activate        # Linux/Mac
venv\Scripts\activate           # Windows

# Instalar dependencias
pip install -r requirements.txt

# Asegurarte de tener PostgreSQL corriendo localmente con los datos del .env
# POSTGRES_HOST=localhost en el .env

# Levantar el servidor
uvicorn main:app --reload --port 8000
```

### Frontend

```bash
cd tpi-prog4-front

# Instalar dependencias
npm install

# Levantar el servidor de desarrollo
npm run dev
```

El frontend queda en http://localhost:5173 y apunta al backend en http://localhost:8000 (configurado en `VITE_API_URL` del `.env`).

---

## Variables de entorno — referencia completa

| Variable | Requerida | Default | Descripción |
|---|---|---|---|
| `POSTGRES_USER` | ✅ | `postgres` | Usuario de PostgreSQL |
| `POSTGRES_PASSWORD` | ✅ | `postgres` | Contraseña de PostgreSQL |
| `POSTGRES_DB` | ✅ | `parcial_db` | Nombre de la base de datos |
| `POSTGRES_HOST` | ✅ | `localhost` | Host de PostgreSQL (Docker lo sobreescribe a `postgres`) |
| `POSTGRES_PORT` | ✅ | `5432` | Puerto de PostgreSQL |
| `SECRET_KEY` | ✅ | — | Clave para firmar los JWT. **Nunca usar el valor de ejemplo en producción** |
| `ALGORITHM` | — | `HS256` | Algoritmo de firma JWT |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | — | `30` | Expiración del access token (minutos) |
| `REFRESH_TOKEN_EXPIRE_DAYS` | — | `7` | Expiración del refresh token (días) |
| `COOKIE_SECURE` | — | `False` | Cookies solo por HTTPS. En localhost debe ser `False` |
| `CLOUDINARY_CLOUD_NAME` | ⚠️ | — | Requerido para subir imágenes de productos |
| `CLOUDINARY_API_KEY` | ⚠️ | — | Requerido para subir imágenes de productos |
| `CLOUDINARY_API_SECRET` | ⚠️ | — | Requerido para subir imágenes de productos |
| `MERCADOPAGO_ACCESS_TOKEN` | ⚠️ | — | Access Token de MP. Requerido para el flujo de pago |
| `MP_WEBHOOK_SECRET` | — | — | Secreto para validar la firma del webhook de MP (si vacío, se omite la validación en dev) |
| `BACKEND_URL` | — | `http://localhost:8001` | URL pública del backend. En MP es la base de las back_urls (`/pagos/retorno`) y el webhook. Para auto-redirect usar la URL https de ngrok |
| `FRONTEND_URL` | — | `http://localhost:5173` | URL del frontend. El backend redirige acá tras confirmar el pago |
| `VITE_API_URL` | — | `http://localhost:8001` | URL del backend vista desde el navegador |
| `VITE_WS_URL` | — | `ws://localhost:8001` | URL del WebSocket vista desde el navegador |

> Las variables marcadas con ⚠️ no impiden que el sistema arranque pero deshabilitan la funcionalidad correspondiente (el endpoint devuelve 503 si se intenta usar sin configurar).

---

## Estructura del proyecto

```
Integrador-Full-Stack/
├── backendProg4/           # API FastAPI
│   ├── app/
│   │   ├── core/           # Config, DB, seguridad, deps, repository base, UoW, WS manager, rate limit
│   │   ├── db/             # Seed inicial (roles, estados, formas de pago, usuarios, catálogo)
│   │   └── modules/        # auth · usuarios · direcciones · categorias · productos ·
│   │                       # ingredientes · unidad_medida · pedidos · pagos · uploads ·
│   │                       # estadisticas · ws · health
│   ├── tests/              # Tests de integración con pytest + TestClient
│   ├── main.py
│   ├── pytest.ini
│   ├── requirements.txt
│   └── Dockerfile
├── tpi-prog4-front/        # SPA React + TypeScript
│   ├── src/
│   │   ├── api/            # Clientes Axios por módulo, con transform snake↔camel
│   │   ├── components/     # Reutilizables (carrito, modales, toasts, PedidosWSGlobal, etc.)
│   │   ├── hooks/          # useProductos, useCategorias, usePedidoWS, useConfirm, etc.
│   │   ├── pages/          # Catálogo, Login, Checkout, MisPedidos, MisDirecciones, PanelPedidos, Admin*, etc.
│   │   ├── stores/         # Zustand: auth, cart, notificaciones, payment, ui, ws
│   │   └── types/          # Interfaces TypeScript
│   ├── vite.config.ts
│   └── Dockerfile
├── docker-compose.yml
├── .env                    # Variables de entorno (no versionado)
└── .env.example            # Plantilla versionada
```

---

## Flujo de pagos con Mercado Pago

El módulo de pagos usa **Checkout Pro** de Mercado Pago.

**Flujo:** el pedido se crea en estado `pendiente` y **solo pasa a `confirmado` (y se descuenta el stock) cuando el pago está aprobado**. La confirmación es autoritativa en el backend y ocurre por dos vías idempotentes: el **webhook** de MP y el puente **`GET /api/v1/pagos/retorno`** (al volver del checkout, MP redirige al backend, que verifica el pago contra la API de MP, lo confirma y reenvía el navegador al frontend → catálogo). Si por algún motivo no se confirmó, `POST /api/v1/pagos/verificar` lo reconcilia buscando el pago por `external_reference`.

**Probar en desarrollo:** como `localhost` no es accesible desde internet y el `auto_return` de MP exige `https`, se expone el **backend** con ngrok:

```bash
ngrok http 8001
# Poné la URL https que muestra ngrok en BACKEND_URL del .env
#   BACKEND_URL=https://<algo>.ngrok-free.app
#   FRONTEND_URL=http://localhost:5173
# Recreá el backend para tomar el .env:
docker compose up -d --force-recreate backend
```

Con eso, al pagar MP redirige solo (auto_return) → backend `/pagos/retorno` → catálogo, con el pedido confirmado. Usá siempre **credenciales y tarjetas de TEST** de Mercado Pago para no mover plata real.

---

## WebSocket — seguimiento de pedidos en tiempo real

El backend expone dos canales WebSocket:

| Endpoint | Quién lo usa | Descripción |
|---|---|---|
| `ws://localhost:8001/ws/pedidos/{id}?token=<jwt>` | Cliente | Recibe actualizaciones de su pedido |
| `ws://localhost:8001/ws/pedidos?token=<jwt>` | Admin / PEDIDOS | Recibe actualizaciones de todos los pedidos |

El frontend se conecta automáticamente cuando el usuario navega a **Mis Pedidos** o al **Panel de Pedidos**, e implementa **reconexión exponencial** (1s → 2s → 4s … con techo de 30s y hasta 10 intentos) ante cortes de red. No requiere configuración adicional.

---

## Tests

El backend tiene tests de integración con `pytest` + `TestClient` de FastAPI. Se ejecutan sobre **PostgreSQL** (base `test_integrador`, creada automáticamente), porque el modelo usa tipos propios de Postgres (`ARRAY`). Cada test recrea el schema y siembra datos mínimos. **53 tests, cobertura ~63%.**

```bash
# Con los contenedores levantados (usa el Postgres del compose):
docker exec integrador_backend python -m pytest -q

# Con cobertura:
docker exec integrador_backend python -m pytest --cov=app --cov-report=term -q

# O localmente, con el venv activado y un PostgreSQL accesible:
cd backendProg4
pytest
```

Archivos disponibles:

| Archivo | Cubre |
|---|---|
| `tests/conftest.py` | Fixtures: engine Postgres de test, session, client, clientes por rol, seed |
| `tests/test_auth.py` | Registro, login, refresh, logout, rate limiting |
| `tests/test_pedidos.py` | Carrito, FSM, cancelación, historial append-only |
| `tests/test_pagos.py` | Preferencia MP, webhook, `procesar_pago` (aprobado→confirmado+stock, idempotencia, rechazado) |
| `tests/test_uploads.py` | Validación MIME, tamaño máximo, subida y destroy |
| `tests/test_estadisticas.py` | KPIs, exclusión de cancelados, queries por período |
| `tests/test_websocket.py` | Rechazo sin token y broadcast de cambio de estado al canal admin |

---

## Solución de problemas frecuentes

**El backend no arranca y dice `SECRET_KEY` faltante**
→ Revisá que el `.env` existe en la raíz del proyecto y tiene `SECRET_KEY` definida.

**Error de conexión a PostgreSQL**
→ Verificá que el contenedor `integrador_db` esté corriendo: `docker compose ps`. Si corrés sin Docker, asegurate de que `POSTGRES_HOST=localhost` en el `.env`.

**El frontend no puede conectarse al backend**
→ Verificá que `VITE_API_URL=http://localhost:8001` en el `.env`. Si lo cambiás, reconstruí el contenedor (`docker compose up --build frontend`).

**Las imágenes de productos no se suben**
→ Cloudinary no está configurado. Completá `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY` y `CLOUDINARY_API_SECRET` en el `.env`.

**El pago con Mercado Pago falla**
→ `MERCADOPAGO_ACCESS_TOKEN` no está configurado o es inválido. Revisá que sea el token de **sandbox**, no el de producción.
