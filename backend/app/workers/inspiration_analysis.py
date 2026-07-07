import logging
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select

from app.config import get_settings
from app.models.inspiration import Inspiration, InspirationGarment, InspirationStatus
from app.services.ai_service import AIService, DetectedGarment
from app.workers.db import get_db_session

logger = logging.getLogger(__name__)


def garment_to_row_fields(garment: DetectedGarment, position: int) -> dict[str, Any]:
    """Convert a DetectedGarment to InspirationGarment database fields."""
    tags_jsonb = {
        "colors": garment.colors or [],
        "pattern": garment.pattern,
        "material": garment.material,
        "style": garment.style or [],
        "formality": garment.formality,
        "confidence": garment.confidence,
    }

    return {
        "position": position,
        "type": garment.type,
        "subtype": garment.subtype,
        "primary_color": garment.primary_color,
        "colors": garment.colors,
        "pattern": garment.pattern,
        "material": garment.material,
        "style": garment.style,
        "formality": garment.formality,
        "description": garment.description,
        "tags": tags_jsonb,
    }


async def update_inspiration_status_to_failed(
    ctx: dict, inspiration_id: str, error_msg: str
) -> None:
    """Update inspiration status to failed in database."""
    try:
        db = get_db_session(ctx)
        try:
            result = await db.execute(
                select(Inspiration).where(Inspiration.id == UUID(inspiration_id))
            )
            inspiration = result.scalar_one_or_none()
            if inspiration:
                inspiration.status = InspirationStatus.failed
                inspiration.ai_raw_response = {"error": error_msg}
                await db.commit()
        finally:
            await db.close()
    except Exception as e:
        logger.error(f"Failed to update inspiration {inspiration_id} status to failed: {e}")


async def analyze_inspiration_image(
    ctx: dict, inspiration_id: str, image_path: str
) -> dict[str, Any]:
    """
    Analyze an inspiration's outfit photo and create InspirationGarment rows.

    Args:
        ctx: arq context
        inspiration_id: UUID of the inspiration to analyze
        image_path: Path to the image file

    Returns:
        Dict with status and detected garment count
    """
    logger.info(f"Starting outfit analysis for inspiration {inspiration_id}")

    if not get_settings().effective_ai_vision_enabled:
        error_msg = "Internal vision disabled; cannot analyze inspiration"
        logger.info(f"{error_msg} {inspiration_id}")
        await update_inspiration_status_to_failed(ctx, inspiration_id, error_msg)
        return {"status": "skipped", "reason": "vision disabled", "inspiration_id": inspiration_id}

    try:
        # Verify image exists
        path = Path(image_path)
        if not path.exists():
            error_msg = f"Image not found: {image_path}"
            logger.error(error_msg)
            await update_inspiration_status_to_failed(ctx, inspiration_id, error_msg)
            return {"status": "error", "error": "Image not found"}

        # Get user's AI endpoints from preferences
        ai_endpoints = None
        db = get_db_session(ctx)
        try:
            result = await db.execute(
                select(Inspiration).where(Inspiration.id == UUID(inspiration_id))
            )
            inspiration = result.scalar_one_or_none()
            if inspiration:
                from app.models.preference import UserPreference

                pref_result = await db.execute(
                    select(UserPreference).where(UserPreference.user_id == inspiration.user_id)
                )
                prefs = pref_result.scalar_one_or_none()
                if prefs and prefs.ai_endpoints:
                    ai_endpoints = prefs.ai_endpoints
                    logger.info(
                        f"Using {len(ai_endpoints)} custom AI endpoints for user {inspiration.user_id}"
                    )
        finally:
            await db.close()

        # Analyze with AI (uses custom endpoints if available)
        ai_service = AIService(endpoints=ai_endpoints)
        analysis = await ai_service.analyze_outfit_image(path)

        logger.info(
            f"Outfit analysis complete for inspiration {inspiration_id}: "
            f"{len(analysis.garments)} garments detected"
        )

        # Update inspiration in database
        db = get_db_session(ctx)
        try:
            result = await db.execute(
                select(Inspiration).where(Inspiration.id == UUID(inspiration_id))
            )
            inspiration = result.scalar_one_or_none()

            if inspiration is None:
                logger.error(f"Inspiration not found: {inspiration_id}")
                return {"status": "error", "error": "Inspiration not found"}

            # Replace existing garments (supports reanalyze)
            await db.execute(
                delete(InspirationGarment).where(
                    InspirationGarment.inspiration_id == inspiration.id
                )
            )

            for position, garment in enumerate(analysis.garments):
                db.add(
                    InspirationGarment(
                        inspiration_id=inspiration.id,
                        **garment_to_row_fields(garment, position),
                    )
                )

            if analysis.garments:
                mean_confidence = sum(g.confidence for g in analysis.garments) / len(
                    analysis.garments
                )
                inspiration.ai_confidence = Decimal(str(round(mean_confidence, 2)))
                inspiration.status = InspirationStatus.ready
            else:
                inspiration.ai_confidence = None
                inspiration.status = InspirationStatus.failed

            inspiration.ai_processed = True
            if analysis.raw_response:
                inspiration.ai_raw_response = {"raw_text": analysis.raw_response}

            await db.commit()
            logger.info(
                f"Updated inspiration {inspiration_id} with {len(analysis.garments)} garments "
                f"(status={inspiration.status})"
            )

            return {
                "status": "success",
                "inspiration_id": inspiration_id,
                "garments": len(analysis.garments),
            }

        finally:
            await db.close()

    except Exception as e:
        error_msg = str(e)
        logger.exception(f"Error analyzing inspiration {inspiration_id}: {error_msg}")
        await update_inspiration_status_to_failed(ctx, inspiration_id, error_msg)
        return {"status": "error", "error": error_msg}
