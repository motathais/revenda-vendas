from types import TracebackType
from typing import Self

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from vendas.adaptadores.persistencia.repositorios import (
    RepositorioVeiculosSqlAlchemy,
    RepositorioVendasSqlAlchemy,
)
from vendas.dominio.erros import ConflitoConcorrencia


class UnidadeDeTrabalhoSqlAlchemy:
    """Uma transação por caso de uso. O que não for confirmado com confirmar() é desfeito.

    Uma violação do índice único de venda ativa (duas compras simultâneas do mesmo
    veículo que passaram pela verificação de versão) vira ConflitoConcorrencia.
    """

    def __init__(self, fabrica_sessoes: sessionmaker[Session]) -> None:
        self._fabrica_sessoes = fabrica_sessoes

    def __enter__(self) -> Self:
        self._sessao = self._fabrica_sessoes()
        self.veiculos = RepositorioVeiculosSqlAlchemy(self._sessao)
        self.vendas = RepositorioVendasSqlAlchemy(self._sessao)
        return self

    def __exit__(
        self,
        tipo_erro: type[BaseException] | None,
        erro: BaseException | None,
        rastreio: TracebackType | None,
    ) -> None:
        self._sessao.rollback()
        self._sessao.close()

    def confirmar(self) -> None:
        try:
            self._sessao.commit()
        except IntegrityError as erro:
            self._sessao.rollback()
            raise ConflitoConcorrencia() from erro
