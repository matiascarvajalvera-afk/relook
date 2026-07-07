from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.schemas.item import ItemResponse
from app.utils.signed_urls import sign_image_url


class InspirationGarmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    inspiration_id: UUID
    position: int
    type: str
    subtype: str | None = None
    colors: list[str] = Field(default_factory=list)
    primary_color: str | None = None
    pattern: str | None = None
    material: str | None = None
    style: list[str] = Field(default_factory=list)
    formality: str | None = None
    description: str | None = None
    tags: dict = Field(default_factory=dict)
    created_at: datetime


class InspirationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    source_url: str | None = None
    source_platform: str | None = None
    image_path: str
    thumbnail_path: str | None = None
    medium_path: str | None = None
    status: str
    ai_processed: bool = False
    ai_confidence: Decimal | None = None
    garments: list[InspirationGarmentResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def image_url(self) -> str:
        return sign_image_url(self.image_path)

    @computed_field
    @property
    def thumbnail_url(self) -> str | None:
        if self.thumbnail_path:
            return sign_image_url(self.thumbnail_path)
        return None

    @computed_field
    @property
    def medium_url(self) -> str | None:
        if self.medium_path:
            return sign_image_url(self.medium_path)
        return None


class InspirationListResponse(BaseModel):
    inspirations: list[InspirationResponse]
    total: int
    page: int
    page_size: int
    has_more: bool


class GarmentMatchResponse(BaseModel):
    item: ItemResponse
    score: float
    breakdown: dict[str, float] = Field(default_factory=dict)


class GarmentMatchesResponse(BaseModel):
    garment: InspirationGarmentResponse
    matches: list[GarmentMatchResponse]
    gap: bool


class InspirationMatchesResponse(BaseModel):
    inspiration_id: UUID
    garments: list[GarmentMatchesResponse]
