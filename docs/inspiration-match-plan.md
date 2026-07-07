# Relook — Inspiration → Recreate-the-Look Plan

Relook is a fork of [Wardrowbe](https://github.com/Anyesh/wardrowbe) that adds the missing loop:
**save outfit inspiration from Instagram/TikTok/Pinterest → match garments against clothes you already own → recreate the look without buying anything.**

## Decisions (project owner, 2026-07-06)
- Foundation: fork/extend Wardrowbe (MIT)
- Scope: personal tool first; community sharing of recreated looks is a later phase
- AI: hybrid — local Ollama vision models (existing AIService) with optional BYOK cloud endpoints
- Platform: self-hosted web + PWA (Android share_target); iOS share extension post-MVP

## Ingestion policy (ToS-safe)
"Share or screenshot": the user uploads a screenshot or shares a post URL/image via the
OS share sheet. The app never calls Instagram/TikTok/Pinterest servers to fetch content.
`source_url` is stored for attribution only. No scraping.

## MVP architecture (v0.1 — attribute matching)
Reuses Wardrowbe's existing VLM tagging infrastructure instead of introducing a torch
dependency. Embedding-based retrieval (marqo-fashionSigLIP + pgvector) is the planned v0.2
behind the same `MatchingService` interface.

1. **Ingest**: `POST /api/v1/inspirations` (multipart image + optional `source_url`).
   Image saved via existing `image_service` conventions.
2. **Analyze** (worker, follows `workers/tagging.py` pattern): AIService vision call with
   `prompts/inspiration_analysis.txt` → structured JSON list of detected garments, each with
   the same attribute vocabulary as `ClothingTags` (type, subtype, colors, pattern, material,
   style, formality, description).
3. **Match** (`services/matching_service.py`): for each detected garment, score all `ready`
   wardrobe items of a compatible type. Weighted attribute scoring:
   type gate (hard) → primary_color/colors (0.35) → style (0.2) → pattern (0.15) →
   formality (0.15) → material (0.15). Returns ranked matches + `gap: true` when best
   score < threshold (0.4).
4. **Recreate view** (frontend): inspiration photo beside per-garment match rows with
   score badges; gaps shown as "missing piece" cards.

## Data model
- `Inspiration`: id, user_id, source_url, source_platform (enum-ish str), image/thumbnail/medium
  paths, status (pending/processing/ready/failed), ai_processed, ai_confidence, ai_raw_response,
  timestamps.
- `InspirationGarment`: id, inspiration_id, position, type, subtype, colors, primary_color,
  pattern, material, style, formality, description, tags JSONB.

## Later phases
- v0.2: fashionSigLIP embeddings + pgvector retrieval; VLM re-rank with explanations
- v0.3: gap analysis dashboard ("80% recreatable"), outfit save-from-match
- v0.4: iOS share extension; community sharing of recreated looks
