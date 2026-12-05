
"""make service dependencies environment aware

Revision ID: 53667c008df4
Revises: bd3288247138
Create Date: 2026-12-04 13:22:58.752274
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "53667c008df4"
down_revision: Union[str, Sequence[str], None] = "bd3288247138"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Allow PostgreSQL to reference a service using
    # organization + environment + service ID.
    op.create_unique_constraint(
        "uq_service_org_environment_id",
        "services",
        ["organization_id", "environment_id", "id"],
    )

    # 2. Add environment_id as nullable initially.
    op.add_column(
        "service_dependencies",
        sa.Column("environment_id", sa.Uuid(), nullable=True),
    )

    # 3. Backfill environment_id using the source service.
    op.execute(
        sa.text("""
            UPDATE service_dependencies AS dependency
            SET environment_id = service.environment_id
            FROM services AS service
            WHERE service.organization_id = dependency.organization_id
              AND service.id = dependency.source_service_id
        """)
    )

    # 4. Verify every dependency received an environment.
    connection = op.get_bind()

    missing_environment_count = connection.execute(
        sa.text("""
            SELECT COUNT(*)
            FROM service_dependencies
            WHERE environment_id IS NULL
        """)
    ).scalar_one()

    if missing_environment_count:
        raise RuntimeError(
            f"Migration aborted: {missing_environment_count} "
            "dependency records could not be assigned an environment."
        )

    # 5. Verify source and target services belong to the same environment.
    cross_environment_count = connection.execute(
        sa.text("""
            SELECT COUNT(*)
            FROM service_dependencies AS dependency
            JOIN services AS source
              ON source.organization_id = dependency.organization_id
             AND source.id = dependency.source_service_id
            JOIN services AS target
              ON target.organization_id = dependency.organization_id
             AND target.id = dependency.target_service_id
            WHERE source.environment_id <> target.environment_id
        """)
    ).scalar_one()

    if cross_environment_count:
        raise RuntimeError(
            f"Migration aborted: {cross_environment_count} dependency "
            "records connect services from different environments."
        )

    # 6. Environment is now safe to make mandatory.
    op.alter_column(
        "service_dependencies",
        "environment_id",
        existing_type=sa.Uuid(),
        nullable=False,
    )

    # 7. Remove the old service foreign keys.
    op.drop_constraint(
        "fk_dependency_source_tenant",
        "service_dependencies",
        type_="foreignkey",
    )

    op.drop_constraint(
        "fk_dependency_target_tenant",
        "service_dependencies",
        type_="foreignkey",
    )

    # 8. Replace the old uniqueness rule.
    op.drop_constraint(
        "uq_service_dependency",
        "service_dependencies",
        type_="unique",
    )

    op.create_unique_constraint(
        "uq_service_dependency",
        "service_dependencies",
        [
            "organization_id",
            "environment_id",
            "source_service_id",
            "target_service_id",
        ],
    )

    # 9. Add environment-aware foreign keys.
    op.create_foreign_key(
        "fk_dependency_source_environment",
        "service_dependencies",
        "services",
        ["organization_id", "environment_id", "source_service_id"],
        ["organization_id", "environment_id", "id"],
        ondelete="CASCADE",
    )

    op.create_foreign_key(
        "fk_dependency_target_environment",
        "service_dependencies",
        "services",
        ["organization_id", "environment_id", "target_service_id"],
        ["organization_id", "environment_id", "id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    # 1. Remove environment-aware foreign keys.
    op.drop_constraint(
        "fk_dependency_source_environment",
        "service_dependencies",
        type_="foreignkey",
    )

    op.drop_constraint(
        "fk_dependency_target_environment",
        "service_dependencies",
        type_="foreignkey",
    )

    # 2. Restore the original dependency uniqueness rule.
    op.drop_constraint(
        "uq_service_dependency",
        "service_dependencies",
        type_="unique",
    )

    op.create_unique_constraint(
        "uq_service_dependency",
        "service_dependencies",
        [
            "organization_id",
            "source_service_id",
            "target_service_id",
        ],
    )

    # 3. Remove the additional Service uniqueness constraint.
    op.drop_constraint(
        "uq_service_org_environment_id",
        "services",
        type_="unique",
    )

    # 4. Restore the original service foreign keys.
    op.create_foreign_key(
        "fk_dependency_source_tenant",
        "service_dependencies",
        "services",
        ["organization_id", "source_service_id"],
        ["organization_id", "id"],
        ondelete="CASCADE",
    )

    op.create_foreign_key(
        "fk_dependency_target_tenant",
        "service_dependencies",
        "services",
        ["organization_id", "target_service_id"],
        ["organization_id", "id"],
        ondelete="CASCADE",
    )

    # 5. Remove the environment column.
    op.drop_column("service_dependencies", "environment_id")
