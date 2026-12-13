"""Add polity_key_figure: links a realm to its key figures.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-13

A realm has many key figures, and a person can be a key figure of more than
one realm, so this is a link table with one row per (polity, person) pair.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "polity_key_figure",
        sa.Column("polity_id", sa.Integer(), nullable=False),
        sa.Column("person_id", sa.Integer(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("licence", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["polity_id"],
            ["polity.id"],
            name=op.f("fk_polity_key_figure_polity_id_polity"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["person_id"],
            ["person.id"],
            name=op.f("fk_polity_key_figure_person_id_person"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("polity_id", "person_id", name=op.f("pk_polity_key_figure")),
    )
    op.create_index(
        op.f("ix_polity_key_figure_person_id"), "polity_key_figure", ["person_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_polity_key_figure_person_id"), table_name="polity_key_figure")
    op.drop_table("polity_key_figure")
