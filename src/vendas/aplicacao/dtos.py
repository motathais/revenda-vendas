from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from vendas.dominio.veiculo import Veiculo
from vendas.dominio.venda import Venda


@dataclass(frozen=True, slots=True)
class CadastroVeiculoEntrada:
    marca: str
    modelo: str
    ano: int
    cor: str
    preco: Decimal


@dataclass(frozen=True, slots=True)
class AtualizacaoVeiculoEntrada:
    marca: str | None = None
    modelo: str | None = None
    ano: int | None = None
    cor: str | None = None
    preco: Decimal | None = None


class ResultadoPagamento(StrEnum):
    APROVADO = "aprovado"
    RECUSADO = "recusado"


@dataclass(frozen=True, slots=True)
class VeiculoSaida:
    id: UUID
    marca: str
    modelo: str
    ano: int
    cor: str
    preco: Decimal
    status: str
    criado_em: datetime
    atualizado_em: datetime

    @classmethod
    def de_entidade(cls, veiculo: Veiculo) -> "VeiculoSaida":
        return cls(
            id=veiculo.id,
            marca=veiculo.marca,
            modelo=veiculo.modelo,
            ano=veiculo.ano,
            cor=veiculo.cor,
            preco=veiculo.preco,
            status=veiculo.status.value,
            criado_em=veiculo.criado_em,
            atualizado_em=veiculo.atualizado_em,
        )


@dataclass(frozen=True, slots=True)
class CompraSaida:
    id: UUID
    veiculo_id: UUID
    comprador_id: UUID
    preco: Decimal
    status: str
    codigo_pagamento: str
    criado_em: datetime
    concluida_em: datetime | None
    cancelada_em: datetime | None
    motivo_cancelamento: str | None
    veiculo: VeiculoSaida | None

    @classmethod
    def de_entidade(cls, venda: Venda, veiculo: Veiculo | None = None) -> "CompraSaida":
        return cls(
            id=venda.id,
            veiculo_id=venda.veiculo_id,
            comprador_id=venda.comprador_id,
            preco=venda.preco,
            status=venda.status.value,
            codigo_pagamento=venda.codigo_pagamento,
            criado_em=venda.criado_em,
            concluida_em=venda.concluida_em,
            cancelada_em=venda.cancelada_em,
            motivo_cancelamento=venda.motivo_cancelamento,
            veiculo=VeiculoSaida.de_entidade(veiculo) if veiculo else None,
        )


@dataclass(frozen=True, slots=True)
class Pagina[T]:
    itens: list[T]
    total: int
    limite: int
    deslocamento: int
