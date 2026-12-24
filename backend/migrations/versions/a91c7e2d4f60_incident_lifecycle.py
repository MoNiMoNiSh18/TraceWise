
"""Add incident lifecycle and audit history.

Revision ID: a91c7e2d4f60
Revises: 53667c008df4
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "a91c7e2d4f60"
down_revision = "53667c008df4"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "incidents",
        sa.Column(
            "acknowledged_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.create_table(
        "incident_events",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "environment_id",
            sa.Uuid(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "incident_id",
            sa.Uuid(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "event_type",
            sa.String(length=40),
            nullable=False,
        ),
        sa.Column(
            "previous_status",
            sa.String(length=20),
            nullable=True,
        ),
        sa.Column(
            "new_status",
            sa.String(length=20),
            nullable=True,
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "actor_api_key_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("api_keys.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "incident_id"],
            ["incidents.organization_id", "incidents.id"],
            name="fk_incident_event_incident_tenant",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "environment_id"],
            ["environments.organization_id", "environments.id"],
            name="fk_incident_event_environment_tenant",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "event_type IN ("
            "'INCIDENT_CREATED', 'ACKNOWLEDGED', "
            "'INVESTIGATION_STARTED', 'RESOLVED', "
            "'REOPENED', 'CLOSED'"
            ")",
            name="valid_incident_event_type",
        ),
    )

    op.create_index(
        "ix_incident_events_org_incident_created",
        "incident_events",
        ["organization_id", "incident_id", "created_at"],
    )


def downgrade():
    op.drop_index(
        "ix_incident_events_org_incident_created",
        table_name="incident_events",
    )
    op.drop_table("incident_events")

    op.drop_column("incidents", "acknowledged_at")
