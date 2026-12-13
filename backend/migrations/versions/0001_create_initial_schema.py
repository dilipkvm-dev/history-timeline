"""Create the initial schema: all History Timeline tables.

Revision ID: 0001
Revises:
Create Date: 2026-12-13

Turns on the PostGIS extension (needed for border_snapshot.territory) and
creates every table, with source/licence on each and checks refusing year 0.
"""

from collections.abc import Sequence

import geoalchemy2
import sqlalchemy as sa
from alembic import op

revision: str = '0001'
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # PostGIS adds map shapes (geometry) to PostgreSQL.
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table('app_user',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('email', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('source', sa.Text(), nullable=False),
    sa.Column('licence', sa.Text(), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_app_user')),
    sa.UniqueConstraint('email', name=op.f('uq_app_user_email'))
    )
    op.create_table('person',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('birth_year', sa.Integer(), nullable=True),
    sa.Column('death_year', sa.Integer(), nullable=True),
    sa.Column('dates_note', sa.Text(), nullable=True),
    sa.Column('wikidata_id', sa.String(length=32), nullable=True),
    sa.Column('source', sa.Text(), nullable=False),
    sa.Column('licence', sa.Text(), nullable=False),
    sa.CheckConstraint("wikidata_id ~ '^Q[0-9]+$'", name=op.f('ck_person_wikidata_id_format')),
    sa.CheckConstraint('birth_year <> 0', name=op.f('ck_person_birth_year_not_zero')),
    sa.CheckConstraint('death_year <> 0', name=op.f('ck_person_death_year_not_zero')),
    sa.CheckConstraint('death_year >= birth_year', name=op.f('ck_person_years_in_order')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_person')),
    sa.UniqueConstraint('wikidata_id', name=op.f('uq_person_wikidata_id'))
    )
    op.create_table('place',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('lat', sa.Float(), nullable=False),
    sa.Column('lon', sa.Float(), nullable=False),
    sa.Column('wikidata_id', sa.String(length=32), nullable=True),
    sa.Column('source', sa.Text(), nullable=False),
    sa.Column('licence', sa.Text(), nullable=False),
    sa.CheckConstraint("wikidata_id ~ '^Q[0-9]+$'", name=op.f('ck_place_wikidata_id_format')),
    sa.CheckConstraint('lat BETWEEN -90 AND 90', name=op.f('ck_place_lat_range')),
    sa.CheckConstraint('lon BETWEEN -180 AND 180', name=op.f('ck_place_lon_range')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_place')),
    sa.UniqueConstraint('wikidata_id', name=op.f('uq_place_wikidata_id'))
    )
    op.create_table('polity',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('start_year', sa.Integer(), nullable=True),
    sa.Column('end_year', sa.Integer(), nullable=True),
    sa.Column('summary', sa.Text(), nullable=True),
    sa.Column('government', sa.Text(), nullable=True),
    sa.Column('source', sa.Text(), nullable=False),
    sa.Column('licence', sa.Text(), nullable=False),
    sa.CheckConstraint('end_year <> 0', name=op.f('ck_polity_end_year_not_zero')),
    sa.CheckConstraint('end_year >= start_year', name=op.f('ck_polity_years_in_order')),
    sa.CheckConstraint('start_year <> 0', name=op.f('ck_polity_start_year_not_zero')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_polity'))
    )
    op.create_table('border_snapshot',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('polity_id', sa.Integer(), nullable=False),
    sa.Column('year', sa.Integer(), nullable=False),
    sa.Column('label', sa.Text(), nullable=True),
    sa.Column('territory', geoalchemy2.types.Geometry(geometry_type='MULTIPOLYGON', srid=4326, dimension=2, spatial_index=False, from_text='ST_GeomFromEWKT', name='geometry', nullable=False), nullable=False),
    sa.Column('source', sa.Text(), nullable=False),
    sa.Column('licence', sa.Text(), nullable=False),
    sa.CheckConstraint('year <> 0', name=op.f('ck_border_snapshot_year_not_zero')),
    sa.ForeignKeyConstraint(['polity_id'], ['polity.id'], name=op.f('fk_border_snapshot_polity_id_polity'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_border_snapshot'))
    )
    op.create_index('ix_border_snapshot_polity_id_year', 'border_snapshot', ['polity_id', 'year'], unique=False)
    op.create_index('ix_border_snapshot_territory', 'border_snapshot', ['territory'], unique=False, postgresql_using='gist')
    op.create_table('event',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('title', sa.Text(), nullable=False),
    sa.Column('category', sa.Text(), nullable=True),
    sa.Column('start_year', sa.Integer(), nullable=False),
    sa.Column('end_year', sa.Integer(), nullable=True),
    sa.Column('is_circa', sa.Boolean(), server_default='false', nullable=False),
    sa.Column('place_id', sa.Integer(), nullable=True),
    sa.Column('summary', sa.Text(), nullable=True),
    sa.Column('one_liner', sa.Text(), nullable=True),
    sa.Column('wikidata_id', sa.String(length=32), nullable=True),
    sa.Column('source', sa.Text(), nullable=False),
    sa.Column('licence', sa.Text(), nullable=False),
    sa.CheckConstraint("wikidata_id ~ '^Q[0-9]+$'", name=op.f('ck_event_wikidata_id_format')),
    sa.CheckConstraint('end_year <> 0', name=op.f('ck_event_end_year_not_zero')),
    sa.CheckConstraint('end_year >= start_year', name=op.f('ck_event_years_in_order')),
    sa.CheckConstraint('start_year <> 0', name=op.f('ck_event_start_year_not_zero')),
    sa.ForeignKeyConstraint(['place_id'], ['place.id'], name=op.f('fk_event_place_id_place'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_event')),
    sa.UniqueConstraint('wikidata_id', name=op.f('uq_event_wikidata_id'))
    )
    op.create_index(op.f('ix_event_place_id'), 'event', ['place_id'], unique=False)
    op.create_index('ix_event_start_year_end_year', 'event', ['start_year', 'end_year'], unique=False)
    op.create_table('rule',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('person_id', sa.Integer(), nullable=False),
    sa.Column('polity_id', sa.Integer(), nullable=False),
    sa.Column('from_year', sa.Integer(), nullable=True),
    sa.Column('to_year', sa.Integer(), nullable=True),
    sa.Column('source', sa.Text(), nullable=False),
    sa.Column('licence', sa.Text(), nullable=False),
    sa.CheckConstraint('from_year <> 0', name=op.f('ck_rule_from_year_not_zero')),
    sa.CheckConstraint('to_year <> 0', name=op.f('ck_rule_to_year_not_zero')),
    sa.CheckConstraint('to_year >= from_year', name=op.f('ck_rule_years_in_order')),
    sa.ForeignKeyConstraint(['person_id'], ['person.id'], name=op.f('fk_rule_person_id_person'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['polity_id'], ['polity.id'], name=op.f('fk_rule_polity_id_polity'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_rule'))
    )
    op.create_index(op.f('ix_rule_person_id'), 'rule', ['person_id'], unique=False)
    op.create_index(op.f('ix_rule_polity_id'), 'rule', ['polity_id'], unique=False)
    op.create_table('saved_item',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('item_type', sa.String(length=16), nullable=False),
    sa.Column('item_id', sa.Integer(), nullable=False),
    sa.Column('saved_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('source', sa.Text(), nullable=False),
    sa.Column('licence', sa.Text(), nullable=False),
    sa.CheckConstraint("item_type IN ('event', 'person', 'polity', 'place')", name=op.f('ck_saved_item_item_type_known')),
    sa.ForeignKeyConstraint(['user_id'], ['app_user.id'], name=op.f('fk_saved_item_user_id_app_user'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_saved_item')),
    sa.UniqueConstraint('user_id', 'item_type', 'item_id', name='uq_saved_item_user_item')
    )
    op.create_table('event_person',
    sa.Column('event_id', sa.Integer(), nullable=False),
    sa.Column('person_id', sa.Integer(), nullable=False),
    sa.Column('source', sa.Text(), nullable=False),
    sa.Column('licence', sa.Text(), nullable=False),
    sa.ForeignKeyConstraint(['event_id'], ['event.id'], name=op.f('fk_event_person_event_id_event'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['person_id'], ['person.id'], name=op.f('fk_event_person_person_id_person'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('event_id', 'person_id', name=op.f('pk_event_person'))
    )
    op.create_index(op.f('ix_event_person_person_id'), 'event_person', ['person_id'], unique=False)
    op.create_table('event_polity',
    sa.Column('event_id', sa.Integer(), nullable=False),
    sa.Column('polity_id', sa.Integer(), nullable=False),
    sa.Column('source', sa.Text(), nullable=False),
    sa.Column('licence', sa.Text(), nullable=False),
    sa.ForeignKeyConstraint(['event_id'], ['event.id'], name=op.f('fk_event_polity_event_id_event'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['polity_id'], ['polity.id'], name=op.f('fk_event_polity_polity_id_polity'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('event_id', 'polity_id', name=op.f('pk_event_polity'))
    )
    op.create_index(op.f('ix_event_polity_polity_id'), 'event_polity', ['polity_id'], unique=False)
    op.create_table('note',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('saved_item_id', sa.Integer(), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('source', sa.Text(), nullable=False),
    sa.Column('licence', sa.Text(), nullable=False),
    sa.ForeignKeyConstraint(['saved_item_id'], ['saved_item.id'], name=op.f('fk_note_saved_item_id_saved_item'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_note'))
    )
    op.create_index(op.f('ix_note_saved_item_id'), 'note', ['saved_item_id'], unique=False)


def downgrade() -> None:
    # Drops every table (and its data). The PostGIS extension is left installed,
    # because other things in the database may use it.
    op.drop_index(op.f('ix_note_saved_item_id'), table_name='note')
    op.drop_table('note')
    op.drop_index(op.f('ix_event_polity_polity_id'), table_name='event_polity')
    op.drop_table('event_polity')
    op.drop_index(op.f('ix_event_person_person_id'), table_name='event_person')
    op.drop_table('event_person')
    op.drop_table('saved_item')
    op.drop_index(op.f('ix_rule_polity_id'), table_name='rule')
    op.drop_index(op.f('ix_rule_person_id'), table_name='rule')
    op.drop_table('rule')
    op.drop_index('ix_event_start_year_end_year', table_name='event')
    op.drop_index(op.f('ix_event_place_id'), table_name='event')
    op.drop_table('event')
    op.drop_index('ix_border_snapshot_territory', table_name='border_snapshot', postgresql_using='gist')
    op.drop_index('ix_border_snapshot_polity_id_year', table_name='border_snapshot')
    op.drop_table('border_snapshot')
    op.drop_table('polity')
    op.drop_table('place')
    op.drop_table('person')
    op.drop_table('app_user')
