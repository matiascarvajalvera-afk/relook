"""Service layer for outfit inspirations."""

from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.inspiration import Inspiration, InspirationStatus
from app.services.image_service import ImageService


class InspirationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, inspiration_id: UUID, user_id: UUID) -> Inspiration | None:
        result = await self.db.execute(
            select(Inspiration)
            .where(and_(Inspiration.id == inspiration_id, Inspiration.user_id == user_id))
            .options(selectinload(Inspiration.garments))
        )
        return result.scalar_one_or_none()

    async def get_list(
        self,
        user_id: UUID,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Inspiration], int]:
        query = (
            select(Inspiration)
            .where(Inspiration.user_id == user_id)
            .options(selectinload(Inspiration.garments))
            .order_by(Inspiration.created_at.desc())
        )

        count_query = (
            select(func.count()).select_from(Inspiration).where(Inspiration.user_id == user_id)
        )
        total = (await self.db.execute(count_query)).scalar() or 0

        query = query.offset((page - 1) * page_size).limit(page_size)
        result = await self.db.execute(query)
        inspirations = list(result.scalars().all())

        return inspirations, total

    async def create(
        self,
        user_id: UUID,
        image_paths: dict[str, str],
        source_url: str | None = None,
        source_platform: str | None = None,
    ) -> Inspiration:
        inspiration = Inspiration(
            user_id=user_id,
            source_url=source_url,
            source_platform=source_platform,
            image_path=image_paths["image_path"],
            thumbnail_path=image_paths.get("thumbnail_path"),
            medium_path=image_paths.get("medium_path"),
            status=InspirationStatus.pending,
        )
        self.db.add(inspiration)
        await self.db.commit()
        await self.db.refresh(inspiration, attribute_names=["garments"])
        return inspiration

    async def mark_processing(self, inspiration: Inspiration) -> Inspiration:
        inspiration.status = InspirationStatus.processing
        await self.db.commit()
        await self.db.refresh(inspiration)
        return inspiration

    async def delete(self, inspiration: Inspiration) -> None:
        # Delete image files first, then the row (garments cascade)
        image_service = ImageService()
        image_service.delete_images(
            {
                "image_path": inspiration.image_path,
                "thumbnail_path": inspiration.thumbnail_path,
                "medium_path": inspiration.medium_path,
            }
        )
        await self.db.delete(inspiration)
        await self.db.commit()
