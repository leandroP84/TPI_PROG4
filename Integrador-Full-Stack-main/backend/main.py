from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRouter

from app.core.database import create_db_and_tables
from app.db.seed import run_seed
from app.modules.health.router import router as health_router
from app.modules.usuarios.router import router as auth_router
from app.modules.direcciones.router import router as direcciones_router
from app.modules.unidad_medida.router import router as unidades_router
from app.modules.categorias.router import router as categorias_router
from app.modules.ingredientes.router import router as ingredientes_router
from app.modules.productos.router import public_router as productos_public_router, admin_router as productos_admin_router
from app.modules.pedidos.router import router as pedidos_router
from app.modules.config.router import router as config_router
from app.modules.uploads.router import router as uploads_router
from app.modules.pagos.router import router as pagos_router
from app.modules.ws.router import router as ws_router
from app.modules.estadisticas.router import router as estadisticas_router
from app.core.errors import register_exception_handlers
from app.core.ratelimit import limiter
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler
import time, logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    run_seed()
    yield


app = FastAPI(title="Food Store API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(ws_router, prefix="/ws", tags=["websocket"])

api = APIRouter(prefix="/api/v1")
api.include_router(auth_router,               prefix="/auth",                tags=["auth"])
api.include_router(direcciones_router,        prefix="/direcciones",         tags=["direcciones"])
api.include_router(unidades_router,           prefix="/unidades-medida",     tags=["unidades-medida"])
api.include_router(categorias_router,         prefix="/categorias",          tags=["categorias"])
api.include_router(ingredientes_router,       prefix="/admin/insumos",       tags=["admin/insumos"])
api.include_router(productos_public_router,   prefix="/productos",           tags=["productos"])
api.include_router(productos_admin_router,    prefix="/admin/productos",     tags=["admin/productos"])
api.include_router(config_router,             prefix="/admin/config/precios", tags=["admin/config"])
api.include_router(pedidos_router,            prefix="/pedidos",             tags=["pedidos"])
api.include_router(pagos_router,              prefix="/pagos",               tags=["pagos"])
api.include_router(uploads_router,            prefix="/uploads",             tags=["uploads"])
api.include_router(estadisticas_router,       prefix="/estadisticas",        tags=["estadisticas"])

app.include_router(api)


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("requests")

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
register_exception_handlers(app)

@app.middleware("http")
async def log_and_time_requests(request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    response.headers["X-Process-Time"] = f"{elapsed:.4f}"
    logger.info("%s %s -> %s %.2fms",
                request.method,
                request.url.path,
                response.status_code,
                elapsed * 1000)
    return response
