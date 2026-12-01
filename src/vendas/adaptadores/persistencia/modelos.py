"""Tabelas do banco de vendas.

vendas.comprador_id não tem chave estrangeira porque o comprador vive em outro
serviço e em outro banco. É apenas o identificador recebido no token.

O índice único parcial uq_vendas_veiculo_ativo garante, no próprio banco, que um
veículo tenha no máximo uma venda ativa (aguardando pagamento ou concluída). É uma
segunda barreira, além do controle de versão feito pela aplicação.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Numeric, String, Uuid, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

_VENDA_ATIVA = text("status IN ('AGUARDANDO_PAGAMENTO', 'CONCLUIDA')")


class Base(DeclarativeBase):
    pass


class VeiculoModelo(Base):
    __tablename__ = "veiculos"
    __table_args__ = (Index("ix_veiculos_status_preco", "status", "preco"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    marca: Mapped[str] = mapped_column(String(60))
    modelo: Mapped[str] = mapped_column(String(60))
    ano: Mapped[int] = mapped_column(Integer)
    cor: Mapped[str] = mapped_column(String(30))
    preco: Mapped[Decimal] = mapped_column(Numeric(12, 2, asdecimal=True))
    status: Mapped[str] = mapped_column(String(20))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    versao: Mapped[int] = mapped_column(Integer, default=1)


class VendaModelo(Base):
    __tablename__ = "vendas"
    __table_args__ = (
        Index(
            "uq_vendas_veiculo_ativo",
            "veiculo_id",
            unique=True,
            postgresql_where=_VENDA_ATIVA,
            sqlite_where=_VENDA_ATIVA,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    veiculo_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("veiculos.id"))
    comprador_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    preco: Mapped[Decimal] = mapped_column(Numeric(12, 2, asdecimal=True))
    status: Mapped[str] = mapped_column(String(25))
    codigo_pagamento: Mapped[str] = mapped_column(String(64), unique=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    concluida_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    motivo_cancelamento: Mapped[str | None] = mapped_column(String(255), nullable=True)
    versao: Mapped[int] = mapped_column(Integer, default=1)
