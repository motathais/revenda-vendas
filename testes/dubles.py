"""Dublês de teste: implementações em memória das portas, usadas nos testes unitários.

Os repositórios guardam cópias das entidades e simulam o controle de versão, para
que os testes de concorrência se comportem como o banco real.
"""

import copy
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from types import TracebackType
from typing import Self
from uuid import UUID

from vendas.dominio.erros import ConflitoConcorrencia
from vendas.dominio.veiculo import StatusVeiculo, Veiculo
from vendas.dominio.venda import Venda


class RepositorioVeiculosEmMemoria:
    def __init__(self) -> None:
        self.itens: dict[UUID, Veiculo] = {}

    def adicionar(self, veiculo: Veiculo) -> None:
        self.itens[veiculo.id] = copy.deepcopy(veiculo)

    def obter(self, veiculo_id: UUID) -> Veiculo | None:
        item = self.itens.get(veiculo_id)
        return copy.deepcopy(item) if item else None

    def obter_varios(self, ids: Iterable[UUID]) -> dict[UUID, Veiculo]:
        return {i: copy.deepcopy(self.itens[i]) for i in ids if i in self.itens}

    def salvar(self, veiculo: Veiculo) -> None:
        if self.itens[veiculo.id].versao != veiculo.versao:
            raise ConflitoConcorrencia()
        veiculo.versao += 1
        self.itens[veiculo.id] = copy.deepcopy(veiculo)

    def listar_por_status(
        self, status: StatusVeiculo, limite: int, deslocamento: int
    ) -> tuple[list[Veiculo], int]:
        encontrados = sorted(
            (v for v in self.itens.values() if v.status is status),
            key=lambda v: (v.preco, v.criado_em),
        )
        pagina = encontrados[deslocamento : deslocamento + limite]
        return [copy.deepcopy(v) for v in pagina], len(encontrados)


class RepositorioVendasEmMemoria:
    def __init__(self) -> None:
        self.itens: dict[UUID, Venda] = {}

    def adicionar(self, venda: Venda) -> None:
        self.itens[venda.id] = copy.deepcopy(venda)

    def obter(self, venda_id: UUID) -> Venda | None:
        item = self.itens.get(venda_id)
        return copy.deepcopy(item) if item else None

    def obter_por_codigo_pagamento(self, codigo_pagamento: str) -> Venda | None:
        encontrada = next(
            (v for v in self.itens.values() if v.codigo_pagamento == codigo_pagamento), None
        )
        return copy.deepcopy(encontrada) if encontrada else None

    def salvar(self, venda: Venda) -> None:
        if self.itens[venda.id].versao != venda.versao:
            raise ConflitoConcorrencia()
        venda.versao += 1
        self.itens[venda.id] = copy.deepcopy(venda)

    def listar(
        self, comprador_id: UUID | None, limite: int, deslocamento: int
    ) -> tuple[list[Venda], int]:
        encontradas = [v for v in self.itens.values() if comprador_id in (None, v.comprador_id)]
        encontradas.sort(key=lambda v: v.criado_em, reverse=True)
        pagina = encontradas[deslocamento : deslocamento + limite]
        return [copy.deepcopy(v) for v in pagina], len(encontradas)


class UnidadeDeTrabalhoEmMemoria:
    def __init__(self) -> None:
        self.veiculos = RepositorioVeiculosEmMemoria()
        self.vendas = RepositorioVendasEmMemoria()
        self.confirmacoes = 0

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        tipo_erro: type[BaseException] | None,
        erro: BaseException | None,
        rastreio: TracebackType | None,
    ) -> None:
        return None

    def confirmar(self) -> None:
        self.confirmacoes += 1


class RelogioFixo:
    """Relógio que avança um segundo a cada leitura, para ordenar registros nos testes."""

    def __init__(self, agora: datetime | None = None) -> None:
        self.atual = agora or datetime(2026, 6, 1, 12, 0, tzinfo=UTC)

    def agora(self) -> datetime:
        self.atual += timedelta(seconds=1)
        return self.atual
