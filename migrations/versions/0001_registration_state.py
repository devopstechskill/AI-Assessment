"""Create offering and registration state tables.

Revision ID: 0001_registration_state
Revises:
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001_registration_state"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "offerings",
        sa.Column("offering_id", sa.String(length=64), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column(
            "next_waitlist_sequence",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
        sa.CheckConstraint(
            "capacity > 0",
            name="ck_offerings_positive_capacity",
        ),
        sa.CheckConstraint(
            "next_waitlist_sequence > 0",
            name="ck_offerings_positive_waitlist_sequence",
        ),
        sa.PrimaryKeyConstraint("offering_id"),
    )
    op.create_table(
        "registrations",
        sa.Column("learner_id", sa.String(length=64), nullable=False),
        sa.Column("offering_id", sa.String(length=64), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("eligible", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("waitlist_sequence", sa.Integer(), nullable=True),
        sa.CheckConstraint(
            "state IN ('ENROLLED', 'WAITLISTED')",
            name="ck_registrations_valid_state",
        ),
        sa.CheckConstraint(
            "(state = 'WAITLISTED' AND waitlist_sequence IS NOT NULL) OR "
            "(state = 'ENROLLED' AND waitlist_sequence IS NULL)",
            name="ck_registrations_waitlist_sequence_state",
        ),
        sa.ForeignKeyConstraint(
            ["offering_id"],
            ["offerings.offering_id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("learner_id"),
        sa.UniqueConstraint(
            "offering_id",
            "waitlist_sequence",
            name="uq_registrations_offering_waitlist_sequence",
        ),
    )


def downgrade() -> None:
    op.drop_table("registrations")
    op.drop_table("offerings")
