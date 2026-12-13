"""Schema fixes: polity.wikidata_id, rule.title, no source/licence on user tables.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-13

- polity gets an optional wikidata_id, with the same format check and
  uniqueness as event, person and place.
- rule gets an optional title (e.g. "king", "emperor", "dictator").
- app_user, saved_item and note lose source and licence: they hold users'
  own data, not historical content.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

USER_TABLES = ("app_user", "saved_item", "note")

# Put back on user tables' existing rows if this migration is undone, because
# the columns were required before it.
DOWNGRADE_SOURCE = "user"
DOWNGRADE_LICENCE = "user-owned"


def upgrade() -> None:
    op.add_column("polity", sa.Column("wikidata_id", sa.String(length=32), nullable=True))
    op.create_unique_constraint(op.f("uq_polity_wikidata_id"), "polity", ["wikidata_id"])
    op.create_check_constraint(
        op.f("ck_polity_wikidata_id_format"), "polity", "wikidata_id ~ '^Q[0-9]+$'"
    )

    op.add_column("rule", sa.Column("title", sa.Text(), nullable=True))

    for table in USER_TABLES:
        op.drop_column(table, "source")
        op.drop_column(table, "licence")


def downgrade() -> None:
    for table in USER_TABLES:
        # Add as optional, fill in existing rows, then make required again.
        for column, value in (("source", DOWNGRADE_SOURCE), ("licence", DOWNGRADE_LICENCE)):
            op.add_column(table, sa.Column(column, sa.Text(), nullable=True))
            op.execute(sa.text(f"UPDATE {table} SET {column} = :value").bindparams(value=value))
            op.alter_column(table, column, nullable=False)

    op.drop_column("rule", "title")

    op.drop_constraint(op.f("ck_polity_wikidata_id_format"), "polity", type_="check")
    op.drop_constraint(op.f("uq_polity_wikidata_id"), "polity", type_="unique")
    op.drop_column("polity", "wikidata_id")
