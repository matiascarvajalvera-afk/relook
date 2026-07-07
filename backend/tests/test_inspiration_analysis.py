from app.services.ai_service import AIService
from app.workers.inspiration_analysis import garment_to_row_fields


class TestGarmentParsing:
    """Tests for outfit-analysis (garments list) JSON parsing."""

    def test_parse_valid_garments_json(self):
        service = AIService()
        response = """
        {
            "garments": [
                {
                    "type": "t-shirt",
                    "subtype": null,
                    "primary_color": "white",
                    "colors": ["white"],
                    "pattern": "solid",
                    "material": "cotton",
                    "style": ["casual"],
                    "formality": "casual",
                    "description": "A plain white t-shirt."
                },
                {
                    "type": "jeans",
                    "subtype": null,
                    "primary_color": "blue",
                    "colors": ["blue"],
                    "pattern": "solid",
                    "material": "denim",
                    "style": ["casual"],
                    "formality": "casual",
                    "description": "Classic blue jeans."
                }
            ]
        }
        """
        garments = service._parse_garments_from_response(response)
        assert len(garments) == 2
        assert garments[0].type == "t-shirt"
        assert garments[0].primary_color == "white"
        assert garments[0].description == "A plain white t-shirt."
        assert garments[1].type == "jeans"
        assert garments[1].material == "denim"
        assert garments[0].confidence > 0

    def test_parse_garments_in_markdown(self):
        service = AIService()
        response = """
        Here's the outfit analysis:
        ```json
        {"garments": [{"type": "dress", "primary_color": "red", "colors": ["red"],
        "pattern": "floral", "formality": "formal", "style": ["elegant"],
        "description": "A red floral dress."}]}
        ```
        """
        garments = service._parse_garments_from_response(response)
        assert len(garments) == 1
        assert garments[0].type == "dress"
        assert garments[0].pattern == "floral"

    def test_parse_bare_list(self):
        """Some models return the array without the wrapper object."""
        service = AIService()
        response = '[{"type": "sneakers", "primary_color": "white", "pattern": "solid"}]'
        garments = service._parse_garments_from_response(response)
        assert len(garments) == 1
        assert garments[0].type == "sneakers"

    def test_skips_garments_with_invalid_type(self):
        service = AIService()
        response = """
        {"garments": [
            {"type": "spacesuit", "primary_color": "white"},
            {"type": "jacket", "primary_color": "black"}
        ]}
        """
        garments = service._parse_garments_from_response(response)
        assert len(garments) == 1
        assert garments[0].type == "jacket"

    def test_invalid_values_are_dropped(self):
        service = AIService()
        response = """
        {"garments": [{"type": "shirt", "primary_color": "neon", "colors": ["blue", "sparkle"],
        "pattern": "wavy", "material": "unobtanium", "style": ["casual", "extreme"],
        "formality": "casual"}]}
        """
        garments = service._parse_garments_from_response(response)
        assert len(garments) == 1
        garment = garments[0]
        assert garment.primary_color is None
        assert garment.colors == ["blue"]
        assert garment.pattern is None
        assert garment.material is None
        assert garment.style == ["casual"]

    def test_color_alias_normalization(self):
        service = AIService()
        response = '{"garments": [{"type": "coat", "primary_color": "charcoal"}]}'
        garments = service._parse_garments_from_response(response)
        assert garments[0].primary_color == "gray"

    def test_unparseable_response_returns_empty(self):
        service = AIService()
        garments = service._parse_garments_from_response("I see a lovely outfit!")
        assert garments == []

    def test_empty_garments_returns_empty(self):
        service = AIService()
        garments = service._parse_garments_from_response('{"garments": []}')
        assert garments == []


class TestGarmentToRowFields:
    """Tests for converting parsed garments to InspirationGarment fields."""

    def test_fields_and_tags_jsonb(self):
        service = AIService()
        response = """
        {"garments": [{"type": "blazer", "subtype": null, "primary_color": "navy",
        "colors": ["navy"], "pattern": "solid", "material": "wool",
        "style": ["classic"], "formality": "business-casual",
        "description": "A navy wool blazer."}]}
        """
        garment = service._parse_garments_from_response(response)[0]
        fields = garment_to_row_fields(garment, position=2)
        assert fields["position"] == 2
        assert fields["type"] == "blazer"
        assert fields["primary_color"] == "navy"
        assert fields["description"] == "A navy wool blazer."
        assert fields["tags"]["material"] == "wool"
        assert fields["tags"]["formality"] == "business-casual"
        assert fields["tags"]["confidence"] == garment.confidence
