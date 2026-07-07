from uuid import uuid4

from app.models.inspiration import InspirationGarment
from app.models.item import ClothingItem
from app.services.matching_service import (
    GAP_THRESHOLD,
    MATCH_WEIGHTS,
    AttributeMatchingBackend,
    compatible_item_types,
)


def _garment(**kwargs) -> InspirationGarment:
    defaults = {
        "id": uuid4(),
        "inspiration_id": uuid4(),
        "position": 0,
        "type": "t-shirt",
        "subtype": None,
        "primary_color": "navy",
        "colors": ["navy"],
        "pattern": "solid",
        "material": "cotton",
        "style": ["casual"],
        "formality": "casual",
        "description": None,
        "tags": {},
    }
    defaults.update(kwargs)
    return InspirationGarment(**defaults)


def _item(**kwargs) -> ClothingItem:
    defaults = {
        "id": uuid4(),
        "user_id": uuid4(),
        "type": "t-shirt",
        "image_path": "test.jpg",
        "primary_color": "navy",
        "colors": ["navy"],
        "pattern": "solid",
        "material": "cotton",
        "style": ["casual"],
        "formality": "casual",
        "season": [],
        "is_archived": False,
    }
    defaults.update(kwargs)
    return ClothingItem(**defaults)


class TestScoring:
    """Tests for the weighted attribute scoring math."""

    def test_weights_sum_to_one(self):
        assert round(sum(MATCH_WEIGHTS.values()), 4) == 1.0

    def test_perfect_match_scores_one(self):
        backend = AttributeMatchingBackend()
        score, breakdown = backend.score_item(_garment(), _item())
        assert score == 1.0
        assert all(value == 1.0 for value in breakdown.values())

    def test_full_mismatch_scores_near_zero(self):
        backend = AttributeMatchingBackend()
        garment = _garment()
        item = _item(
            primary_color="red",
            colors=["red"],
            pattern="striped",
            material="leather",
            style=["sporty"],
            formality="formal",
        )
        score, breakdown = backend.score_item(garment, item)
        # Only formality contributes: casual→formal distance 3/4 → 0.25 * 0.15 weight
        assert breakdown["color"] == 0.0
        assert breakdown["style"] == 0.0
        assert breakdown["pattern"] == 0.0
        assert breakdown["material"] == 0.0
        assert breakdown["formality"] == 0.25
        assert score == round(0.25 * MATCH_WEIGHTS["formality"], 4)

    def test_missing_attributes_score_neutral(self):
        backend = AttributeMatchingBackend()
        garment = _garment(pattern=None, material=None, style=[], formality=None)
        item = _item()
        score, breakdown = backend.score_item(garment, item)
        assert breakdown["color"] == 1.0
        assert breakdown["style"] == 0.5
        assert breakdown["pattern"] == 0.5
        assert breakdown["formality"] == 0.5
        assert breakdown["material"] == 0.5
        # 0.35 * 1.0 + 0.5 * (0.20 + 0.15 + 0.15 + 0.15)
        assert score == 0.675

    def test_secondary_color_overlap_scores_partial(self):
        backend = AttributeMatchingBackend()
        garment = _garment(primary_color="navy", colors=["navy", "white"])
        item = _item(primary_color="white", colors=["white", "navy"])
        _, breakdown = backend.score_item(garment, item)
        # Primary colors differ but each primary appears in the other's colors
        assert breakdown["color"] == 0.7

    def test_adjacent_formality_scores_partial(self):
        backend = AttributeMatchingBackend()
        garment = _garment(formality="casual")
        item = _item(formality="smart-casual")
        _, breakdown = backend.score_item(garment, item)
        assert breakdown["formality"] == 0.75


class TestTypeGate:
    """Tests for the hard type-compatibility gate."""

    def test_top_types_are_compatible(self):
        assert "shirt" in compatible_item_types("t-shirt")
        assert "sweater" in compatible_item_types("top")

    def test_bottoms_do_not_match_tops(self):
        assert "jeans" not in compatible_item_types("t-shirt")
        assert "t-shirt" not in compatible_item_types("pants")

    def test_footwear_group(self):
        assert compatible_item_types("sneakers") == compatible_item_types("boots")
        assert "sandals" in compatible_item_types("shoes")

    def test_accessory_only_matches_itself_and_generic(self):
        assert compatible_item_types("hat") == frozenset({"hat", "accessories"})

    def test_unknown_type_matches_nothing(self):
        assert compatible_item_types("unknown") == frozenset()

    async def test_gate_excludes_incompatible_items(self):
        backend = AttributeMatchingBackend()
        garment = _garment(type="t-shirt")
        items = [_item(type="jeans"), _item(type="shirt"), _item(type="sneakers")]
        results = await backend.match_garments([garment], items)
        assert len(results) == 1
        matched_types = {match.item.type for match in results[0].matches}
        assert matched_types == {"shirt"}


class TestGapFlag:
    """Tests for the wardrobe-gap flag."""

    async def test_no_candidates_flags_gap(self):
        backend = AttributeMatchingBackend()
        garment = _garment(type="dress")
        results = await backend.match_garments([garment], [_item(type="t-shirt")])
        assert results[0].gap is True
        assert results[0].matches == []

    async def test_low_best_score_flags_gap(self):
        backend = AttributeMatchingBackend()
        garment = _garment()
        bad_item = _item(
            primary_color="red",
            colors=["red"],
            pattern="striped",
            material="leather",
            style=["sporty"],
            formality="formal",
        )
        results = await backend.match_garments([garment], [bad_item])
        assert results[0].matches[0].score < GAP_THRESHOLD
        assert results[0].gap is True

    async def test_good_match_is_not_gap(self):
        backend = AttributeMatchingBackend()
        results = await backend.match_garments([_garment()], [_item()])
        assert results[0].gap is False
        assert results[0].matches[0].score == 1.0


class TestRankingAndLimit:
    """Tests for ranking order and per-garment limit."""

    async def test_matches_sorted_by_score_desc(self):
        backend = AttributeMatchingBackend()
        garment = _garment()
        good = _item()
        worse = _item(primary_color="red", colors=["red"], pattern="striped")
        results = await backend.match_garments([garment], [worse, good])
        scores = [match.score for match in results[0].matches]
        assert scores == sorted(scores, reverse=True)
        assert results[0].matches[0].item is good

    async def test_limit_per_garment(self):
        backend = AttributeMatchingBackend()
        garment = _garment()
        items = [_item() for _ in range(10)]
        results = await backend.match_garments([garment], items, limit_per_garment=3)
        assert len(results[0].matches) == 3

    async def test_one_result_per_garment(self):
        backend = AttributeMatchingBackend()
        garments = [_garment(type="t-shirt"), _garment(type="jeans"), _garment(type="sneakers")]
        results = await backend.match_garments(garments, [_item()])
        assert len(results) == 3
        assert [r.garment.type for r in results] == ["t-shirt", "jeans", "sneakers"]
