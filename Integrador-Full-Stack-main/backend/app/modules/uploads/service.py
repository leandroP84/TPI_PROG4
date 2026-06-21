import cloudinary
import cloudinary.uploader
from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

_ALLOWED_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
_MAX_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


def _configure() -> None:
    if not all([settings.CLOUDINARY_CLOUD_NAME, settings.CLOUDINARY_API_KEY, settings.CLOUDINARY_API_SECRET]):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cloudinary no está configurado. Revisá CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY y CLOUDINARY_API_SECRET en el .env.",
        )
    cloudinary.config(
        cloud_name=settings.CLOUDINARY_CLOUD_NAME,
        api_key=settings.CLOUDINARY_API_KEY,
        api_secret=settings.CLOUDINARY_API_SECRET,
        secure=True,
    )


class UploadsService:
    @staticmethod
    async def upload(file: UploadFile) -> dict:
        _configure()

        # validar content-type (estricto: solo jpeg/png/webp)
        ct = (file.content_type or "").lower()
        if ct not in _ALLOWED_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Formato no soportado. Usá: jpeg, png o webp.",
            )

        # validar tamaño (max 5 MB)
        contents = await file.read()
        if len(contents) > _MAX_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"El archivo supera el máximo permitido de {_MAX_SIZE_BYTES // (1024 * 1024)} MB.",
            )

        result = cloudinary.uploader.upload(
            contents,
            folder="food_store",
            resource_type="image",
            allowed_formats=["jpg", "jpeg", "png", "webp"],
        )
        return {"url": result["secure_url"], "public_id": result["public_id"]}

    @staticmethod
    def destroy(public_id: str) -> None:
        _configure()
        result = cloudinary.uploader.destroy(public_id)
        if result.get("result") not in ("ok", "not found"):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Error al eliminar la imagen en Cloudinary.",
            )
