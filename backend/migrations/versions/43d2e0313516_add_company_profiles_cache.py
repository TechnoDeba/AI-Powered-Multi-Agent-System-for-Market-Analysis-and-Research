"""add company profiles cache

Revision ID: 43d2e0313516
Revises: 939765735375
Create Date: 2026-12-30 11:28:16.996023
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Revision identifiers
revision: str = "43d2e0313516"
down_revision: Union[str, Sequence[str], None] = "939765735375"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    op.create_table(
        "company_profiles",

        sa.Column(
            "ticker",
            sa.String(length=20),
            primary_key=True,
            nullable=False
        ),

        sa.Column(
            "company_name",
            sa.String(length=255),
            nullable=False
        ),

        sa.Column(
            "exchange",
            sa.String(length=50),
            nullable=False
        ),

        sa.Column(
            "quote_type",
            sa.String(length=30),
            nullable=False
        ),

        sa.Column(
            "sector",
            sa.String(length=150),
            nullable=False
        ),

        sa.Column(
            "industry",
            sa.String(length=200),
            nullable=False
        ),

        sa.Column(
            "business_summary",
            sa.Text(),
            nullable=True
        ),

        sa.Column(
            "currency",
            sa.String(length=10),
            nullable=False
        ),

        sa.Column(
            "market_cap",
            sa.Float(),
            nullable=True
        ),

        sa.Column(
            "cached_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False
        ),
    )


def downgrade() -> None:

    op.drop_table("company_profiles")