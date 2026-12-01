"""Entidade Veiculo e seu ciclo de vida.

Um veículo passa por três estados:

    DISPONIVEL -> RESERVADO   quando um comprador inicia a compra
    RESERVADO  -> VENDIDO     quando o pagamento é aprovado
    RESERVADO  -> DISPONIVEL  quando a compra é cancelada ou o pagamento é recusado

Somente veículos DISPONIVEL podem ser editados. Isso impede, por exemplo, alterar o
preço de um carro que já tem uma compra em andamento.

O campo versao é usado para controle de concorrência otimista. Se dois compradores
tentarem reservar o mesmo veículo ao mesmo tempo, apenas a primeira gravação passa.
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import StrEnum
from uuid import UUID, uuid4

from vendas.dominio.erros import (
    DadosVeiculoInvalidos,
    TransicaoInvalida,
    VeiculoIndisponivel,
    VeiculoNaoEditavel,
)

ANO_MINIMO = 1900
PRECO_MAXIMO = Decimal("99999999.99")
_CENTAVOS = Decimal("0.01")


class StatusVeiculo(StrEnum):
    DISPONIVEL = "DISPONIVEL"
    RESERVADO = "RESERVADO"
    VENDIDO = "VENDIDO"


def _texto(campo: str, valor: str, tamanho_maximo: int) -> str:
    normalizado = " ".join(valor.split())
    if not normalizado or len(normalizado) > tamanho_maximo:
        raise DadosVeiculoInvalidos(f"{campo} deve ter entre 1 e {tamanho_maximo} caracteres.")
    return normalizado


def _ano(valor: int, agora: datetime) -> int:
    ano_maximo = agora.year + 1  # o mercado vende modelos do ano seguinte
    if not ANO_MINIMO <= valor <= ano_maximo:
        raise DadosVeiculoInvalidos(f"Ano deve estar entre {ANO_MINIMO} e {ano_maximo}.")
    return valor


def _preco(valor: Decimal | int | str) -> Decimal:
    try:
        preco = Decimal(str(valor)).quantize(_CENTAVOS, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError) as erro:
        raise DadosVeiculoInvalidos("Preço inválido.") from erro
    if preco <= 0 or preco > PRECO_MAXIMO:
        raise DadosVeiculoInvalidos("Preço deve ser maior que zero.")
    return preco


@dataclass(slots=True)
class Veiculo:
    id: UUID
    marca: str
    modelo: str
    ano: int
    cor: str
    preco: Decimal
    status: StatusVeiculo
    criado_em: datetime
    atualizado_em: datetime
    versao: int = 1

    @classmethod
    def criar(
        cls,
        *,
        marca: str,
        modelo: str,
        ano: int,
        cor: str,
        preco: Decimal | int | str,
        agora: datetime,
    ) -> "Veiculo":
        return cls(
            id=uuid4(),
            marca=_texto("Marca", marca, 60),
            modelo=_texto("Modelo", modelo, 60),
            ano=_ano(ano, agora),
            cor=_texto("Cor", cor, 30),
            preco=_preco(preco),
            status=StatusVeiculo.DISPONIVEL,
            criado_em=agora,
            atualizado_em=agora,
        )

    def atualizar(
        self,
        *,
        agora: datetime,
        marca: str | None = None,
        modelo: str | None = None,
        ano: int | None = None,
        cor: str | None = None,
        preco: Decimal | int | str | None = None,
    ) -> None:
        if self.status is not StatusVeiculo.DISPONIVEL:
            raise VeiculoNaoEditavel()
        # Valida tudo antes de alterar qualquer campo, para nunca deixar o objeto
        # em estado parcialmente atualizado.
        nova_marca = _texto("Marca", marca, 60) if marca is not None else self.marca
        novo_modelo = _texto("Modelo", modelo, 60) if modelo is not None else self.modelo
        novo_ano = _ano(ano, agora) if ano is not None else self.ano
        nova_cor = _texto("Cor", cor, 30) if cor is not None else self.cor
        novo_preco = _preco(preco) if preco is not None else self.preco

        self.marca, self.modelo, self.ano = nova_marca, novo_modelo, novo_ano
        self.cor, self.preco = nova_cor, novo_preco
        self.atualizado_em = agora

    def reservar(self, agora: datetime) -> None:
        if self.status is not StatusVeiculo.DISPONIVEL:
            raise VeiculoIndisponivel()
        self.status = StatusVeiculo.RESERVADO
        self.atualizado_em = agora

    def marcar_como_vendido(self, agora: datetime) -> None:
        if self.status is not StatusVeiculo.RESERVADO:
            raise TransicaoInvalida("Somente veículos reservados podem ser vendidos.")
        self.status = StatusVeiculo.VENDIDO
        self.atualizado_em = agora

    def liberar(self, agora: datetime) -> None:
        if self.status is not StatusVeiculo.RESERVADO:
            raise TransicaoInvalida("Somente veículos reservados podem ser liberados.")
        self.status = StatusVeiculo.DISPONIVEL
        self.atualizado_em = agora
