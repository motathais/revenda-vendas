"""Portas que a camada de aplicação de vendas espera do mundo externo."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from types import TracebackType
from typing import Protocol, Self
from uuid import UUID

from vendas.dominio.veiculo import StatusVeiculo, Veiculo
from vendas.dominio.venda import Venda


class Papel(StrEnum):
    COMPRADOR = "COMPRADOR"
    ADMINISTRADOR = "ADMINISTRADOR"


@dataclass(frozen=True, slots=True)
class Solicitante:
    """Quem está fazendo a requisição, segundo o token validado."""

    sujeito: UUID
    papel: Papel

    @property
    def e_administrador(self) -> bool:
        return self.papel is Papel.ADMINISTRADOR


class RepositorioVeiculos(Protocol):
    def adicionar(self, veiculo: Veiculo) -> None: ...

    def obter(self, veiculo_id: UUID) -> Veiculo | None: ...

    def obter_varios(self, ids: Iterable[UUID]) -> dict[UUID, Veiculo]: ...

    def salvar(self, veiculo: Veiculo) -> None:
        """Grava alterações. Lança ConflitoConcorrencia se a versão mudou."""
        ...

    def listar_por_status(
        self, status: StatusVeiculo, limite: int, deslocamento: int
    ) -> tuple[list[Veiculo], int]:
        """Lista por status, ordenado por preço crescente. Retorna (itens, total)."""
        ...


class RepositorioVendas(Protocol):
    def adicionar(self, venda: Venda) -> None: ...

    def obter(self, venda_id: UUID) -> Venda | None: ...

    def obter_por_codigo_pagamento(self, codigo_pagamento: str) -> Venda | None: ...

    def salvar(self, venda: Venda) -> None: ...

    def listar(
        self, comprador_id: UUID | None, limite: int, deslocamento: int
    ) -> tuple[list[Venda], int]: ...


class UnidadeDeTrabalho(Protocol):
    veiculos: RepositorioVeiculos
    vendas: RepositorioVendas

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        tipo_erro: type[BaseException] | None,
        erro: BaseException | None,
        rastreio: TracebackType | None,
    ) -> None: ...

    def confirmar(self) -> None: ...


class VerificadorToken(Protocol):
    def verificar(self, token: str) -> Solicitante: ...


class Relogio(Protocol):
    def agora(self) -> datetime: ...
