import logging
from typing import Annotated
from fastapi import APIRouter, Depends, File, UploadFile, status

logger = logging.getLogger(__name__)

from app.core.deps import require_role
from app.modules.usuarios.models import UsuarioPublic
from app.modules.uploads.service import UploadsService

router = APIRouter()


@router.post("/imagen", status_code=status.HTTP_201_CREATED)
async def upload_imagen(
    file: UploadFile = File(...),
    _admin: UsuarioPublic = Depends(require_role(["ADMIN", "STOCK"])),
):
    """Sube una imagen a Cloudinary. Devuelve la URL pública y el public_id para futuras eliminaciones."""
    logger.info("upload_imagen: filename=%s content_type=%s", file.filename, file.content_type)
    return await UploadsService.upload(file)


@router.delete("/imagen/{public_id:path}", status_code=status.HTTP_204_NO_CONTENT)
def delete_imagen(
    public_id: str,
    _admin: Annotated[UsuarioPublic, Depends(require_role(["ADMIN", "STOCK"]))],
):
    """Elimina una imagen de Cloudinary por su public_id. El public_id puede contener slashes (ej: food_store/abc123)."""
    UploadsService.destroy(public_id)
