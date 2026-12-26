"""Add group_orders and group_order_items tables for shared group ordering.

Revision ID: 0005_group_orders
Revises: 0004_agent_conversations
Create Date: 2026-12-26
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_group_orders"
down_revision: str | Sequence[str] | None = "0004_agent_conversations"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "group_orders",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("share_code", sa.String(length=24), nullable=False),
        sa.Column("host_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("restaurant_id", sa.BigInteger(), nullable=True),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="OPEN", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('OPEN', 'LOCKED', 'CLOSED')",
            name="ck_group_orders_status",
        ),
        sa.ForeignKeyConstraint(["host_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("share_code"),
    )
    op.create_index("ix_group_orders_share_code", "group_orders", ["share_code"], unique=True)
    op.create_index("ix_group_orders_host_user_id", "group_orders", ["host_user_id"])
    op.create_index("ix_group_orders_restaurant_id", "group_orders", ["restaurant_id"])
    op.create_index(
        "ix_group_orders_host_created",
        "group_orders",
        ["host_user_id", "created_at"],
    )

    op.create_table(
        "group_order_items",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("group_order_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("participant_name", sa.String(length=80), nullable=False),
        sa.Column("dish_id", sa.BigInteger(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price_inr", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("quantity BETWEEN 1 AND 50", name="ck_group_order_items_qty_range"),
        sa.CheckConstraint("unit_price_inr > 0", name="ck_group_order_items_price_positive"),
        sa.ForeignKeyConstraint(["group_order_id"], ["group_orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["dish_id"], ["dishes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_group_order_items_group_order_id",
        "group_order_items",
        ["group_order_id"],
    )
    op.create_index("ix_group_order_items_dish_id", "group_order_items", ["dish_id"])
    op.create_index(
        "ix_group_order_items_group_created",
        "group_order_items",
        ["group_order_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_group_order_items_group_created", table_name="group_order_items")
    op.drop_index("ix_group_order_items_dish_id", table_name="group_order_items")
    op.drop_index("ix_group_order_items_group_order_id", table_name="group_order_items")
    op.drop_table("group_order_items")
    op.drop_index("ix_group_orders_host_created", table_name="group_orders")
    op.drop_index("ix_group_orders_restaurant_id", table_name="group_orders")
    op.drop_index("ix_group_orders_host_user_id", table_name="group_orders")
    op.drop_index("ix_group_orders_share_code", table_name="group_orders")
    op.drop_table("group_orders")
