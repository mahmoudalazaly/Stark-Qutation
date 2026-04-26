"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-04-17
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


# -----------------------------------------------------------------------------
# Enum handling note
# -----------------------------------------------------------------------------
# Postgres does NOT support `CREATE TYPE ... IF NOT EXISTS`, and SQLAlchemy's
# postgres dialect attaches a `before_create` hook to every Enum-typed column
# that unconditionally issues `CREATE TYPE ...` (without IF NOT EXISTS) the
# first time a table referencing it is created. That means even a simple
# re-run of the first migration against a DB where the enum already exists
# (e.g. after a crash between CREATE TYPE and CREATE TABLE, or when the DB
# volume survives a `docker compose down` + `up`) blows up with:
#
#     psycopg.errors.DuplicateObject: type "user_role" already exists
#
# The robust pattern: create the enum types idempotently via a DO-block with
# `IF NOT EXISTS`, then reference them from columns with
# `postgresql.ENUM(..., create_type=False)` so SQLAlchemy does NOT try to
# create them itself during `create_table`.
# -----------------------------------------------------------------------------


def _create_enum_if_not_exists(name: str, values: list[str]) -> None:
    values_sql = ", ".join(f"'{v}'" for v in values)
    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = '{name}') THEN
                CREATE TYPE {name} AS ENUM ({values_sql});
            END IF;
        END
        $$;
        """
    )


def upgrade() -> None:
    # Idempotent enum creation.
    _create_enum_if_not_exists("user_role",    ["admin", "procurement", "sales"])
    _create_enum_if_not_exists("order_status", ["in_progress", "completed"])

    # Reference the enums WITHOUT letting SQLAlchemy try to CREATE TYPE again.
    user_role    = postgresql.ENUM("admin", "procurement", "sales",
                                   name="user_role",   create_type=False)
    order_status = postgresql.ENUM("in_progress", "completed",
                                   name="order_status", create_type=False)

    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True, index=True),
        sa.Column("full_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("hashed_password", sa.String(255), nullable=True),
        sa.Column("role", user_role, nullable=False, server_default="sales"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("is_m365", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.Column("last_login_at", sa.DateTime, nullable=True),
    )

    op.create_table(
        "orders",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(255), nullable=False, index=True),
        sa.Column("client_name", sa.String(255), nullable=False, index=True),
        sa.Column("client_attention_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("client_attention_email", sa.String(255), nullable=False, server_default=""),
        sa.Column("client_address", sa.String(500), nullable=False, server_default=""),
        sa.Column("client_city", sa.String(255), nullable=False, server_default=""),
        sa.Column("status", order_status, nullable=False, server_default="in_progress"),
        sa.Column("currency", sa.String(3), nullable=False, server_default="EGP"),
        sa.Column("created_by_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "bom_items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("order_id", sa.Integer, sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("position", sa.Integer, nullable=False, server_default="0"),
        sa.Column("item", sa.String(255), nullable=False, server_default=""),
        sa.Column("part_number", sa.String(128), nullable=False, server_default=""),
        sa.Column("description", sa.Text, nullable=False, server_default=""),
        sa.Column("qty", sa.Integer, nullable=False, server_default="1"),
        sa.Column("supplier", sa.String(255), nullable=False, server_default=""),
        sa.Column("unit_cost", sa.Float, nullable=False, server_default="0"),
        sa.Column("unit_price", sa.Float, nullable=False, server_default="0"),
        sa.Column("vat_status", sa.String(16), nullable=False, server_default="exclusive"),
        sa.Column("notes", sa.Text, nullable=False, server_default=""),
    )

    op.create_table(
        "order_stages",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("order_id", sa.Integer, sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("stage_key", sa.String(32), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("is_completed", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("completed_at", sa.DateTime, nullable=True),
        sa.Column("completed_by_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True),
    )

    op.create_table(
        "quotations",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("order_id", sa.Integer, sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("number", sa.Integer, nullable=False, index=True),
        sa.Column("year", sa.Integer, nullable=False),
        sa.Column("reference", sa.String(64), nullable=False, unique=True),
        sa.Column("subject", sa.String(255), nullable=False),
        sa.Column("payment_terms", sa.Text, nullable=False, server_default=""),
        sa.Column("currency_pricing", sa.Text, nullable=False, server_default=""),
        sa.Column("vat", sa.Text, nullable=False, server_default=""),
        sa.Column("delivery_timeline", sa.Text, nullable=False, server_default=""),
        sa.Column("validity", sa.Text, nullable=False, server_default=""),
        sa.Column("warranty_support", sa.Text, nullable=False, server_default=""),
        sa.Column("subtotal", sa.Float, nullable=False, server_default="0"),
        sa.Column("vat_amount", sa.Float, nullable=False, server_default="0"),
        sa.Column("grand_total", sa.Float, nullable=False, server_default="0"),
        sa.Column("filename", sa.String(500), nullable=False),
        sa.Column("file_path", sa.String(1000), nullable=False),
        sa.Column("email_log", sa.JSON, nullable=False, server_default="[]"),
        sa.Column("created_by_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "app_settings",
        sa.Column("key", sa.String(128), primary_key=True),
        sa.Column("value", sa.JSON, nullable=True),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "quotation_counter",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("next_number", sa.Integer, nullable=False, server_default="1001"),
    )


def downgrade() -> None:
    op.drop_table("quotation_counter")
    op.drop_table("app_settings")
    op.drop_table("quotations")
    op.drop_table("order_stages")
    op.drop_table("bom_items")
    op.drop_table("orders")
    op.drop_table("users")
    op.execute("DROP TYPE IF EXISTS order_status;")
    op.execute("DROP TYPE IF EXISTS user_role;")
