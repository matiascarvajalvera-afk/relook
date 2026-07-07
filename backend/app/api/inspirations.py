import logging
from typing import Annotated
from uuid import UUID

from arq import create_pool
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models.inspiration import Inspiration, InspirationStatus
from app.models.user import User
from app.schemas.inspiration import (
    GarmentMatchesResponse,
    GarmentMatchResponse,
    InspirationGarmentResponse,
    InspirationListResponse,
    InspirationMatchesResponse,
    InspirationResponse,
)
from app.schemas.item import ItemResponse
from app.services.image_service import ImageService
from app.services.inspiration_service import InspirationService
from app.services.matching_service import MatchingService
from app.utils.auth import get_current_user
from app.workers.settings import get_redis_settings

logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter(prefix="/inspirations", tags=["Inspirations"])


async def _queue_analysis(inspiration: Inspiration) -> bool:
    """Queue the outfit analysis job. Returns True when the job was enqueued."""
    try:
        redis = await create_pool(get_redis_settings())
        try:
            full_image_path = f"{settings.storage_path}/{inspiration.image_path}"
            await redis.enqueue_job(
                "analyze_inspiration_image",
                str(inspiration.id),
                full_image_path,
                _queue_name="arq:tagging",
            )
            logger.info(f"Queued outfit analysis job for inspiration {inspiration.id}")
            return True
        finally:
            await redis.aclose()
    except Exception as e:
        # Don't fail the upload if queueing fails
        logger.error(f"Failed to queue outfit analysis job: {e}")
        return False


@router.get("", response_model=InspirationListResponse)
async def list_inspirations(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> InspirationListResponse:
    inspiration_service = InspirationService(db)
    inspirations, total = await inspiration_service.get_list(
        user_id=current_user.id,
        page=page,
        page_size=page_size,
    )

    return InspirationListResponse(
        inspirations=[InspirationResponse.model_validate(i) for i in inspirations],
        total=total,
        page=page,
        page_size=page_size,
        has_more=(page * page_size) < total,
    )


@router.post("", response_model=InspirationResponse, status_code=status.HTTP_201_CREATED)
async def create_inspiration(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    image: UploadFile = File(...),
    source_url: str | None = Form(None),
    source_platform: str | None = Form(None),
) -> InspirationResponse:
    # Validate and process image
    image_service = ImageService()
    inspiration_service = InspirationService(db)

    content = await image.read()
    content_type = image.content_type or "application/octet-stream"

    if not image_service.validate_image(content, content_type):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image file. Supported formats: JPEG, PNG, WebP, HEIC",
        )

    # Process and store image
    try:
        image_paths = await image_service.process_and_store(
            user_id=current_user.id,
            image_data=content,
            original_filename=image.filename or "upload.jpg",
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from None

    inspiration = await inspiration_service.create(
        user_id=current_user.id,
        image_paths=image_paths,
        source_url=source_url,
        source_platform=source_platform,
    )

    # Queue outfit analysis job
    if await _queue_analysis(inspiration):
        inspiration = await inspiration_service.mark_processing(inspiration)

    return InspirationResponse.model_validate(inspiration)


@router.get("/{inspiration_id}", response_model=InspirationResponse)
async def get_inspiration(
    inspiration_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> InspirationResponse:
    inspiration_service = InspirationService(db)
    inspiration = await inspiration_service.get_by_id(inspiration_id, current_user.id)
    if inspiration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inspiration not found",
        )
    return InspirationResponse.model_validate(inspiration)


@router.get("/{inspiration_id}/matches", response_model=InspirationMatchesResponse)
async def get_inspiration_matches(
    inspiration_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    limit_per_garment: int = Query(5, ge=1, le=20),
) -> InspirationMatchesResponse:
    inspiration_service = InspirationService(db)
    inspiration = await inspiration_service.get_by_id(inspiration_id, current_user.id)
    if inspiration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inspiration not found",
        )

    if inspiration.status != InspirationStatus.ready:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Inspiration is not ready for matching (status: {inspiration.status})",
        )

    matching_service = MatchingService(db)
    results = await matching_service.match_inspiration(
        inspiration_id=inspiration_id,
        user_id=current_user.id,
        limit_per_garment=limit_per_garment,
    )

    return InspirationMatchesResponse(
        inspiration_id=inspiration_id,
        garments=[
            GarmentMatchesResponse(
                garment=InspirationGarmentResponse.model_validate(result.garment),
                matches=[
                    GarmentMatchResponse(
                        item=ItemResponse.model_validate(match.item),
                        score=match.score,
                        breakdown=match.breakdown,
                    )
                    for match in result.matches
                ],
                gap=result.gap,
            )
            for result in results or []
        ],
    )


@router.post("/{inspiration_id}/reanalyze", response_model=InspirationResponse)
async def reanalyze_inspiration(
    inspiration_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> InspirationResponse:
    inspiration_service = InspirationService(db)
    inspiration = await inspiration_service.get_by_id(inspiration_id, current_user.id)
    if inspiration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inspiration not found",
        )

    if not await _queue_analysis(inspiration):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to queue analysis job",
        )

    inspiration = await inspiration_service.mark_processing(inspiration)
    return InspirationResponse.model_validate(inspiration)


@router.delete("/{inspiration_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_inspiration(
    inspiration_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> None:
    inspiration_service = InspirationService(db)
    inspiration = await inspiration_service.get_by_id(inspiration_id, current_user.id)
    if inspiration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inspiration not found",
        )
    await inspiration_service.delete(inspiration)
