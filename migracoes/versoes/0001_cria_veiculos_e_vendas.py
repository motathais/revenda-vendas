"""Cria as tabelas de veículos e vendas.

Revision ID: 0001
Revises:
Create Date: 2026-11-18
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

VENDA_ATIVA = sa.text("status IN ('AGUARDANDO_PAGAMENTO', 'CONCLUIDA')")


def upgrade() -> None:
    op.create_table(
        "veiculos",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("marca", sa.String(60), nullable=False),
        sa.Column("modelo", sa.String(60), nullable=False),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("cor", sa.String(30), nullable=False),
        sa.Column("preco", sa.Numeric(12, 2), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("versao", sa.Integer(), nullable=False, server_default="1"),
        sa.CheckConstraint("preco > 0", name="ck_veiculos_preco_positivo"),
        sa.CheckConstraint(
            "status IN ('DISPONIVEL', 'RESERVADO', 'VENDIDO')", name="ck_veiculos_status"
        ),
    )
    op.create_index("ix_veiculos_status_preco", "veiculos", ["status", "preco"])

    op.create_table(
        "vendas",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("veiculo_id", sa.Uuid(), sa.ForeignKey("veiculos.id"), nullable=False),
        sa.Column("comprador_id", sa.Uuid(), nullable=False),
        sa.Column("preco", sa.Numeric(12, 2), nullable=False),
        sa.Column("status", sa.String(25), nullable=False),
        sa.Column("codigo_pagamento", sa.String(64), nullable=False, unique=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("concluida_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelada_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("motivo_cancelamento", sa.String(255), nullable=True),
        sa.Column("versao", sa.Integer(), nullable=False, server_default="1"),
        sa.CheckConstraint(
            "status IN ('AGUARDANDO_PAGAMENTO', 'CONCLUIDA', 'CANCELADA')",
            name="ck_vendas_status",
        ),
    )
    op.create_index("ix_vendas_comprador_id", "vendas", ["comprador_id"])
    op.create_index(
        "uq_vendas_veiculo_ativo",
        "vendas",
        ["veiculo_id"],
        unique=True,
        postgresql_where=VENDA_ATIVA,
        sqlite_where=VENDA_ATIVA,
    )


def downgrade() -> None:
    op.drop_index("uq_vendas_veiculo_ativo", table_name="vendas")
    op.drop_index("ix_vendas_comprador_id", table_name="vendas")
    op.drop_table("vendas")
    op.drop_index("ix_veiculos_status_preco", table_name="veiculos")
    op.drop_table("veiculos")
