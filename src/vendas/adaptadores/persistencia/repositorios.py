"""Repositórios SQLAlchemy do contexto de Vendas.

As gravações de alteração usam controle de concorrência otimista. O UPDATE só
afeta a linha se a coluna versao ainda for a mesma que foi lida. Se outra transação
já alterou o registro, nenhuma linha é afetada e a operação falha com
ConflitoConcorrencia, em vez de sobrescrever silenciosamente o trabalho alheio.
"""

from collections.abc import Iterable
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from vendas.adaptadores.persistencia.modelos import VeiculoModelo, VendaModelo
from vendas.dominio.erros import ConflitoConcorrencia
from vendas.dominio.veiculo import StatusVeiculo, Veiculo
from vendas.dominio.venda import StatusVenda, Venda


def _utc(valor: datetime | None) -> datetime | None:
    if valor is None:
        return None
    return valor if valor.tzinfo else valor.replace(tzinfo=UTC)


def _dinheiro(valor: Decimal) -> Decimal:
    return Decimal(valor).quantize(Decimal("0.01"))


def _veiculo_para_entidade(m: VeiculoModelo) -> Veiculo:
    return Veiculo(
        id=m.id,
        marca=m.marca,
        modelo=m.modelo,
        ano=m.ano,
        cor=m.cor,
        preco=_dinheiro(m.preco),
        status=StatusVeiculo(m.status),
        criado_em=_utc(m.criado_em),  # type: ignore[arg-type]
        atualizado_em=_utc(m.atualizado_em),  # type: ignore[arg-type]
        versao=m.versao,
    )


def _venda_para_entidade(m: VendaModelo) -> Venda:
    return Venda(
        id=m.id,
        veiculo_id=m.veiculo_id,
        comprador_id=m.comprador_id,
        preco=_dinheiro(m.preco),
        status=StatusVenda(m.status),
        codigo_pagamento=m.codigo_pagamento,
        criado_em=_utc(m.criado_em),  # type: ignore[arg-type]
        atualizado_em=_utc(m.atualizado_em),  # type: ignore[arg-type]
        concluida_em=_utc(m.concluida_em),
        cancelada_em=_utc(m.cancelada_em),
        motivo_cancelamento=m.motivo_cancelamento,
        versao=m.versao,
    )


class RepositorioVeiculosSqlAlchemy:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def adicionar(self, veiculo: Veiculo) -> None:
        self._sessao.add(
            VeiculoModelo(
                id=veiculo.id,
                marca=veiculo.marca,
                modelo=veiculo.modelo,
                ano=veiculo.ano,
                cor=veiculo.cor,
                preco=veiculo.preco,
                status=veiculo.status.value,
                criado_em=veiculo.criado_em,
                atualizado_em=veiculo.atualizado_em,
                versao=veiculo.versao,
            )
        )

    def obter(self, veiculo_id: UUID) -> Veiculo | None:
        modelo = self._sessao.get(VeiculoModelo, veiculo_id, populate_existing=True)
        return _veiculo_para_entidade(modelo) if modelo else None

    def obter_varios(self, ids: Iterable[UUID]) -> dict[UUID, Veiculo]:
        lista_ids = list(ids)
        if not lista_ids:
            return {}
        linhas = self._sessao.scalars(select(VeiculoModelo).where(VeiculoModelo.id.in_(lista_ids)))
        return {linha.id: _veiculo_para_entidade(linha) for linha in linhas}

    def salvar(self, veiculo: Veiculo) -> None:
        resultado = self._sessao.execute(
            update(VeiculoModelo)
            .where(VeiculoModelo.id == veiculo.id, VeiculoModelo.versao == veiculo.versao)
            .values(
                marca=veiculo.marca,
                modelo=veiculo.modelo,
                ano=veiculo.ano,
                cor=veiculo.cor,
                preco=veiculo.preco,
                status=veiculo.status.value,
                atualizado_em=veiculo.atualizado_em,
                versao=veiculo.versao + 1,
            )
            .execution_options(synchronize_session=False)
        )
        if resultado.rowcount != 1:  # type: ignore[attr-defined]
            raise ConflitoConcorrencia()
        veiculo.versao += 1

    def listar_por_status(
        self, status: StatusVeiculo, limite: int, deslocamento: int
    ) -> tuple[list[Veiculo], int]:
        condicao = VeiculoModelo.status == status.value
        total = self._sessao.scalar(select(func.count()).where(condicao)) or 0
        linhas = self._sessao.scalars(
            select(VeiculoModelo)
            .where(condicao)
            .order_by(VeiculoModelo.preco.asc(), VeiculoModelo.criado_em.asc())
            .limit(limite)
            .offset(deslocamento)
        )
        return [_veiculo_para_entidade(linha) for linha in linhas], total


class RepositorioVendasSqlAlchemy:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def adicionar(self, venda: Venda) -> None:
        self._sessao.add(
            VendaModelo(
                id=venda.id,
                veiculo_id=venda.veiculo_id,
                comprador_id=venda.comprador_id,
                preco=venda.preco,
                status=venda.status.value,
                codigo_pagamento=venda.codigo_pagamento,
                criado_em=venda.criado_em,
                atualizado_em=venda.atualizado_em,
                concluida_em=venda.concluida_em,
                cancelada_em=venda.cancelada_em,
                motivo_cancelamento=venda.motivo_cancelamento,
                versao=venda.versao,
            )
        )

    def obter(self, venda_id: UUID) -> Venda | None:
        modelo = self._sessao.get(VendaModelo, venda_id, populate_existing=True)
        return _venda_para_entidade(modelo) if modelo else None

    def obter_por_codigo_pagamento(self, codigo_pagamento: str) -> Venda | None:
        modelo = self._sessao.scalar(
            select(VendaModelo).where(VendaModelo.codigo_pagamento == codigo_pagamento)
        )
        return _venda_para_entidade(modelo) if modelo else None

    def salvar(self, venda: Venda) -> None:
        resultado = self._sessao.execute(
            update(VendaModelo)
            .where(VendaModelo.id == venda.id, VendaModelo.versao == venda.versao)
            .values(
                status=venda.status.value,
                atualizado_em=venda.atualizado_em,
                concluida_em=venda.concluida_em,
                cancelada_em=venda.cancelada_em,
                motivo_cancelamento=venda.motivo_cancelamento,
                versao=venda.versao + 1,
            )
            .execution_options(synchronize_session=False)
        )
        if resultado.rowcount != 1:  # type: ignore[attr-defined]
            raise ConflitoConcorrencia()
        venda.versao += 1

    def listar(
        self, comprador_id: UUID | None, limite: int, deslocamento: int
    ) -> tuple[list[Venda], int]:
        consulta = select(VendaModelo)
        contagem = select(func.count()).select_from(VendaModelo)
        if comprador_id is not None:
            consulta = consulta.where(VendaModelo.comprador_id == comprador_id)
            contagem = contagem.where(VendaModelo.comprador_id == comprador_id)
        total = self._sessao.scalar(contagem) or 0
        linhas = self._sessao.scalars(
            consulta.order_by(VendaModelo.criado_em.desc()).limit(limite).offset(deslocamento)
        )
        return [_venda_para_entidade(linha) for linha in linhas], total
