from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID

# revision identifiers, used by Alembic.
revision: str = "c4d5e6f7a8b9"
down_revision: str | None = "e1f2g3h4i5j6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

inspiration_status = sa.Enum("pending", "processing", "ready", "failed", name="inspiration_status")


def upgrade() -> None:
    op.create_table(
        "inspirations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_url", sa.String(1000), nullable=True),
        sa.Column("source_platform", sa.String(50), nullable=True),
        sa.Column("image_path", sa.String(500), nullable=False),
        sa.Column("thumbnail_path", sa.String(500), nullable=True),
        sa.Column("medium_path", sa.String(500), nullable=True),
        sa.Column("status", inspiration_status, nullable=False, server_default="pending"),
        sa.Column("ai_processed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("ai_confidence", sa.Numeric(3, 2), nullable=True),
        sa.Column("ai_raw_response", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_inspirations_user_id", "inspirations", ["user_id"])

    op.create_table(
        "inspiration_garments",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "inspiration_id",
            UUID(as_uuid=True),
            sa.ForeignKey("inspirations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("type", sa.String(50), nullable=False),
        sa.Column("subtype", sa.String(50), nullable=True),
        sa.Column("colors", ARRAY(sa.String()), nullable=True),
        sa.Column("primary_color", sa.String(50), nullable=True),
        sa.Column("pattern", sa.String(50), nullable=True),
        sa.Column("material", sa.String(50), nullable=True),
        sa.Column("style", ARRAY(sa.String()), nullable=True),
        sa.Column("formality", sa.String(50), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("tags", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index(
        "ix_inspiration_garments_inspiration_id", "inspiration_garments", ["inspiration_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_inspiration_garments_inspiration_id", table_name="inspiration_garments")
    op.drop_table("inspiration_garments")
    op.drop_index("ix_inspirations_user_id", table_name="inspirations")
    op.drop_table("inspirations")
    inspiration_status.drop(op.get_bind(), checkfirst=True)
