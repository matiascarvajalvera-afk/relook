"""Match inspiration garments against wardrobe items.

v0.1 uses weighted attribute scoring (AttributeMatchingBackend). An
embedding-based backend (fashionSigLIP + pgvector) is planned as v0.2 behind
the same MatchingBackend interface.
"""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.inspiration import Inspiration, InspirationGarment
from app.models.item import ClothingItem, ItemStatus

logger = logging.getLogger(__name__)

# Attribute weights from the plan doc. Type is a hard gate, not a weight.
MATCH_WEIGHTS: dict[str, float] = {
    "color": 0.35,
    "style": 0.20,
    "pattern": 0.15,
    "formality": 0.15,
    "material": 0.15,
}

# Below this best-match score the garment is flagged as a wardrobe gap
GAP_THRESHOLD = 0.4

# Score used when either side lacks data for an attribute (unknown, not a mismatch)
NEUTRAL_SCORE = 0.5

# Ordered formality scale for distance-based scoring
FORMALITY_SCALE = ["very-casual", "casual", "smart-casual", "business-casual", "formal"]

# Type compatibility groups derived from the clothing_analysis.txt vocabulary.
# A detected garment matches items whose type is in the same group.
TOPS = frozenset({"shirt", "t-shirt", "top", "polo", "blouse", "tank-top", "sweater", "hoodie"})
BOTTOMS = frozenset({"pants", "jeans", "shorts", "skirt"})
FULL_BODY = frozenset({"dress", "jumpsuit"})
OUTERWEAR = frozenset({"jacket", "coat", "blazer", "vest", "cardigan"})
FOOTWEAR = frozenset({"shoes", "sneakers", "boots", "sandals"})

_TYPE_GROUPS: list[frozenset[str]] = [TOPS, BOTTOMS, FULL_BODY, OUTERWEAR, FOOTWEAR]

# Accessory types only match themselves (plus the generic "accessories" bucket)
_ACCESSORY_TYPES = frozenset({"hat", "scarf", "belt", "bag", "tie", "socks", "accessories"})


def compatible_item_types(garment_type: str) -> frozenset[str]:
    """Return the set of wardrobe item types compatible with a detected garment type."""
    for group in _TYPE_GROUPS:
        if garment_type in group:
            return group
    if garment_type in _ACCESSORY_TYPES:
        if garment_type == "accessories":
            return _ACCESSORY_TYPES
        return frozenset({garment_type, "accessories"})
    return frozenset()


def _color_score(garment: InspirationGarment, item: ClothingItem) -> float:
    garment_colors = {c for c in [garment.primary_color, *(garment.colors or [])] if c}
    item_colors = {c for c in [item.primary_color, *(item.colors or [])] if c}
    if not garment_colors or not item_colors:
        return NEUTRAL_SCORE
    if garment.primary_color and garment.primary_color == item.primary_color:
        return 1.0
    if (garment.primary_color and garment.primary_color in item_colors) or (
        item.primary_color and item.primary_color in garment_colors
    ):
        return 0.7
    overlap = len(garment_colors & item_colors)
    if overlap:
        return round(overlap / len(garment_colors | item_colors), 4)
    return 0.0


def _style_score(garment: InspirationGarment, item: ClothingItem) -> float:
    garment_styles = set(garment.style or [])
    item_styles = set(item.style or [])
    if not garment_styles or not item_styles:
        return NEUTRAL_SCORE
    return round(len(garment_styles & item_styles) / len(garment_styles | item_styles), 4)


def _pattern_score(garment: InspirationGarment, item: ClothingItem) -> float:
    if not garment.pattern or not item.pattern:
        return NEUTRAL_SCORE
    return 1.0 if garment.pattern == item.pattern else 0.0


def _formality_score(garment: InspirationGarment, item: ClothingItem) -> float:
    if not garment.formality or not item.formality:
        return NEUTRAL_SCORE
    if garment.formality not in FORMALITY_SCALE or item.formality not in FORMALITY_SCALE:
        return NEUTRAL_SCORE
    distance = abs(FORMALITY_SCALE.index(garment.formality) - FORMALITY_SCALE.index(item.formality))
    return round(1.0 - distance / (len(FORMALITY_SCALE) - 1), 4)


def _material_score(garment: InspirationGarment, item: ClothingItem) -> float:
    if not garment.material or not item.material:
        return NEUTRAL_SCORE
    return 1.0 if garment.material == item.material else 0.0


@dataclass(frozen=True)
class GarmentMatch:
    item: ClothingItem
    score: float
    breakdown: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class GarmentMatchResult:
    garment: InspirationGarment
    matches: list[GarmentMatch]
    gap: bool


class MatchingBackend(ABC):
    """Interface for garment→wardrobe matching backends.

    v0.1: AttributeMatchingBackend (weighted attribute scoring).
    v0.2: embedding backend can slot in here without API changes.
    """

    @abstractmethod
    async def match_garments(
        self,
        garments: list[InspirationGarment],
        items: list[ClothingItem],
        limit_per_garment: int = 5,
    ) -> list[GarmentMatchResult]: ...


class AttributeMatchingBackend(MatchingBackend):
    """Weighted attribute scoring with a hard type-compatibility gate."""

    def score_item(
        self, garment: InspirationGarment, item: ClothingItem
    ) -> tuple[float, dict[str, float]]:
        breakdown = {
            "color": _color_score(garment, item),
            "style": _style_score(garment, item),
            "pattern": _pattern_score(garment, item),
            "formality": _formality_score(garment, item),
            "material": _material_score(garment, item),
        }
        score = sum(MATCH_WEIGHTS[attr] * value for attr, value in breakdown.items())
        return round(score, 4), breakdown

    async def match_garments(
        self,
        garments: list[InspirationGarment],
        items: list[ClothingItem],
        limit_per_garment: int = 5,
    ) -> list[GarmentMatchResult]:
        results: list[GarmentMatchResult] = []

        for garment in garments:
            allowed_types = compatible_item_types(garment.type)
            candidates = [item for item in items if item.type in allowed_types]

            scored = [
                GarmentMatch(item=item, score=score, breakdown=breakdown)
                for item in candidates
                for score, breakdown in [self.score_item(garment, item)]
            ]
            scored.sort(key=lambda m: m.score, reverse=True)
            matches = scored[:limit_per_garment]

            gap = not matches or matches[0].score < GAP_THRESHOLD
            results.append(GarmentMatchResult(garment=garment, matches=matches, gap=gap))

        return results


class MatchingService:
    def __init__(self, db: AsyncSession, backend: MatchingBackend | None = None):
        self.db = db
        self.backend = backend or AttributeMatchingBackend()

    async def match_inspiration(
        self,
        inspiration_id: UUID,
        user_id: UUID,
        limit_per_garment: int = 5,
    ) -> list[GarmentMatchResult] | None:
        """Match every detected garment of an inspiration against the user's wardrobe.

        Returns None when the inspiration doesn't exist or belongs to another user.
        """
        result = await self.db.execute(
            select(Inspiration)
            .where(and_(Inspiration.id == inspiration_id, Inspiration.user_id == user_id))
            .options(selectinload(Inspiration.garments))
        )
        inspiration = result.scalar_one_or_none()
        if inspiration is None:
            return None

        items_result = await self.db.execute(
            select(ClothingItem).where(
                and_(
                    ClothingItem.user_id == user_id,
                    ClothingItem.status == ItemStatus.ready,
                    ClothingItem.is_archived.is_(False),
                )
            )
        )
        items = list(items_result.scalars().all())

        return await self.backend.match_garments(
            inspiration.garments, items, limit_per_garment=limit_per_garment
        )
