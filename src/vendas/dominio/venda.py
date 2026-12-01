"""Entidade Venda (a compra de um veículo) e seu ciclo de vida.

    AGUARDANDO_PAGAMENTO -> CONCLUIDA  pagamento aprovado (efetivação da compra)
    AGUARDANDO_PAGAMENTO -> CANCELADA  pagamento recusado ou cancelamento

Do ponto de vista da revenda é uma venda. Do ponto de vista do comprador é uma
compra, e é por isso que a API usa o recurso /compras.

A venda guarda apenas o identificador do comprador (comprador_id), que vem do token
emitido pelo serviço de identidade. Nenhum dado pessoal do comprador é armazenado
aqui, o que mantém os dados de clientes separados dos dados transacionais.

O preço é copiado do veículo no momento da compra. Assim, o valor cobrado fica
registrado mesmo que o cadastro do veículo mude depois.

Cada transição da venda altera também o veículo (reservar, vender, liberar). As duas
mudanças acontecem juntas, dentro da mesma transação, para que nunca exista uma venda
concluída com o veículo ainda disponível, nem um veículo reservado sem venda pendente.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from vendas.dominio.erros import TransicaoInvalida
from vendas.dominio.veiculo import Veiculo


class StatusVenda(StrEnum):
    AGUARDANDO_PAGAMENTO = "AGUARDANDO_PAGAMENTO"
    CONCLUIDA = "CONCLUIDA"
    CANCELADA = "CANCELADA"


@dataclass(slots=True)
class Venda:
    id: UUID
    veiculo_id: UUID
    comprador_id: UUID
    preco: Decimal
    status: StatusVenda
    codigo_pagamento: str
    criado_em: datetime
    atualizado_em: datetime
    concluida_em: datetime | None = None
    cancelada_em: datetime | None = None
    motivo_cancelamento: str | None = None
    versao: int = 1

    @classmethod
    def iniciar(cls, *, veiculo: Veiculo, comprador_id: UUID, agora: datetime) -> "Venda":
        veiculo.reservar(agora)
        return cls(
            id=uuid4(),
            veiculo_id=veiculo.id,
            comprador_id=comprador_id,
            preco=veiculo.preco,
            status=StatusVenda.AGUARDANDO_PAGAMENTO,
            codigo_pagamento=uuid4().hex,
            criado_em=agora,
            atualizado_em=agora,
        )

    def concluir(self, veiculo: Veiculo, agora: datetime) -> None:
        self._garantir_pendente()
        veiculo.marcar_como_vendido(agora)
        self.status = StatusVenda.CONCLUIDA
        self.concluida_em = agora
        self.atualizado_em = agora

    def cancelar(self, veiculo: Veiculo, motivo: str, agora: datetime) -> None:
        self._garantir_pendente()
        veiculo.liberar(agora)
        self.status = StatusVenda.CANCELADA
        self.motivo_cancelamento = motivo[:255]
        self.cancelada_em = agora
        self.atualizado_em = agora

    def pertence_a(self, comprador_id: UUID) -> bool:
        return self.comprador_id == comprador_id

    def _garantir_pendente(self) -> None:
        if self.status is not StatusVenda.AGUARDANDO_PAGAMENTO:
            raise TransicaoInvalida(
                f"Compra com status {self.status.value} não pode mais ser alterada."
            )
