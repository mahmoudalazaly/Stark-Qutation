"""custom roles + permission matrix

Revision ID: 0002_custom_roles
Revises: 0001_initial
Create Date: 2026-04-24

Replaces the fixed `user_role` Postgres enum on `users.role` with a proper
many-to-one relationship to a new `roles` table, plus a `role_permissions`
join that admins can edit at runtime to define custom roles.

Migration steps (all in one transaction):
  1. Create `roles` and `role_permissions` tables.
  2. Seed the three system roles (admin, procurement, sales) with default perms.
  3. Add nullable `role_id` column on `users`.
  4. Backfill `role_id` from the existing `role` enum value.
  5. Make `role_id` NOT NULL and add FK.
  6. Drop `users.role` column and the `user_role` enum type.
"""
from alembic import op
import sqlalchemy as sa


revision = "0002_custom_roles"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


SYSTEM_ROLES = [
    # (key, name, description, is_system, is_admin, permission_keys)
    ("admin", "Admin", "Full system access — manages users, roles, and settings.", True, True, [
        "orders.view", "orders.create", "orders.edit", "orders.delete",
        "stages.update",
        "quotation.generate", "quotation.download", "quotation.regenerate", "quotation.send",
        "admin.users", "admin.roles", "admin.settings",
    ]),
    ("procurement", "Procurement", "Maintains orders and BOM items.", True, False, [
        "orders.view", "orders.create", "orders.edit",
        "stages.update",
    ]),
    ("sales", "Sales", "Generates, downloads, and sends quotation offers to clients.", True, False, [
        "orders.view",
        "quotation.generate", "quotation.download",
        "quotation.regenerate", "quotation.send",
        "stages.update",
    ]),
]


def upgrade() -> None:
    conn = op.get_bind()

    # 1. roles
    op.create_table(
        "roles",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("key", sa.String(64), nullable=False, unique=True, index=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("description", sa.String(512), nullable=False, server_default=""),
        sa.Column("is_system", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("is_admin", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "role_permissions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("role_id", sa.Integer, sa.ForeignKey("roles.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("permission_key", sa.String(64), nullable=False, index=True),
        sa.UniqueConstraint("role_id", "permission_key", name="uq_role_permission"),
    )

    # 2. Seed system roles
    role_id_by_key: dict[str, int] = {}
    for key, name, description, is_system, is_admin, perms in SYSTEM_ROLES:
        result = conn.execute(
            sa.text("""
                INSERT INTO roles (key, name, description, is_system, is_admin)
                VALUES (:key, :name, :description, :is_system, :is_admin)
                RETURNING id
            """),
            {"key": key, "name": name, "description": description,
             "is_system": is_system, "is_admin": is_admin},
        )
        role_id = result.scalar_one()
        role_id_by_key[key] = role_id
        for p in perms:
            conn.execute(
                sa.text("INSERT INTO role_permissions (role_id, permission_key) VALUES (:rid, :pk)"),
                {"rid": role_id, "pk": p},
            )

    # 3. Add nullable role_id to users
    op.add_column("users", sa.Column("role_id", sa.Integer, nullable=True))

    # 4. Backfill from existing role enum
    conn.execute(sa.text(
        "UPDATE users SET role_id = :rid WHERE role = 'admin'"
    ), {"rid": role_id_by_key["admin"]})
    conn.execute(sa.text(
        "UPDATE users SET role_id = :rid WHERE role = 'procurement'"
    ), {"rid": role_id_by_key["procurement"]})
    conn.execute(sa.text(
        "UPDATE users SET role_id = :rid WHERE role = 'sales'"
    ), {"rid": role_id_by_key["sales"]})

    # Safety net: any NULL (shouldn't happen with enum constraints, but be defensive)
    conn.execute(sa.text(
        "UPDATE users SET role_id = :rid WHERE role_id IS NULL"
    ), {"rid": role_id_by_key["sales"]})

    # 5. NOT NULL + FK
    op.alter_column("users", "role_id", nullable=False)
    op.create_foreign_key(
        "fk_users_role_id_roles",
        "users", "roles",
        ["role_id"], ["id"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_users_role_id", "users", ["role_id"])

    # 6. Drop old enum column + type
    op.drop_column("users", "role")
    op.execute("DROP TYPE IF EXISTS user_role;")


def downgrade() -> None:
    # Recreate the legacy enum + column.
    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'user_role') THEN
                CREATE TYPE user_role AS ENUM ('admin', 'procurement', 'sales');
            END IF;
        END
        $$;
    """)
    op.add_column(
        "users",
        sa.Column("role",
                  sa.Enum("admin", "procurement", "sales",
                          name="user_role", native_enum=True, create_type=False),
                  nullable=False, server_default="sales"),
    )

    conn = op.get_bind()
    conn.execute(sa.text("""
        UPDATE users u
        SET role = CAST(r.key AS user_role)
        FROM roles r
        WHERE u.role_id = r.id AND r.key IN ('admin', 'procurement', 'sales')
    """))

    op.drop_index("ix_users_role_id", table_name="users")
    op.drop_constraint("fk_users_role_id_roles", "users", type_="foreignkey")
    op.drop_column("users", "role_id")

    op.drop_table("role_permissions")
    op.drop_table("roles")
