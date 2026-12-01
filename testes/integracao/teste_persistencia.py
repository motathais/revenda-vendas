"""Testes do repositório contra um banco real (SQLite), cobrindo concorrência."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session, sessionmaker

from vendas.adaptadores.persistencia.unidade_de_trabalho import UnidadeDeTrabalhoSqlAlchemy
from vendas.dominio.erros import ConflitoConcorrencia
from vendas.dominio.veiculo import StatusVeiculo, Veiculo
from vendas.dominio.venda import Venda

AGORA = datetime(2026, 6, 1, tzinfo=UTC)


def gravar_veiculo(fabrica_sessoes: sessionmaker[Session]) -> Veiculo:
    veiculo = Veiculo.criar(
        marca="VW", modelo="Gol", ano=2015, cor="Branco", preco="25000", agora=AGORA
    )
    with UnidadeDeTrabalhoSqlAlchemy(fabrica_sessoes) as uow:
        uow.veiculos.adicionar(veiculo)
        uow.confirmar()
    return veiculo


def teste_versao_desatualizada_e_recusada(fabrica_sessoes: sessionmaker[Session]) -> None:
    veiculo = gravar_veiculo(fabrica_sessoes)

    with UnidadeDeTrabalhoSqlAlchemy(fabrica_sessoes) as primeira:
        copia_a = primeira.veiculos.obter(veiculo.id)
    with UnidadeDeTrabalhoSqlAlchemy(fabrica_sessoes) as segunda:
        copia_b = segunda.veiculos.obter(veiculo.id)
    assert copia_a is not None and copia_b is not None

    with UnidadeDeTrabalhoSqlAlchemy(fabrica_sessoes) as uow:
        copia_a.reservar(AGORA)
        uow.veiculos.salvar(copia_a)
        uow.confirmar()

    with UnidadeDeTrabalhoSqlAlchemy(fabrica_sessoes) as uow:
        copia_b.reservar(AGORA)
        with pytest.raises(ConflitoConcorrencia):
            uow.veiculos.salvar(copia_b)

    with UnidadeDeTrabalhoSqlAlchemy(fabrica_sessoes) as uow:
        gravado = uow.veiculos.obter(veiculo.id)
    assert gravado is not None
    assert gravado.status is StatusVeiculo.RESERVADO
    assert gravado.versao == 2


def teste_indice_impede_duas_vendas_ativas(fabrica_sessoes: sessionmaker[Session]) -> None:
    veiculo = gravar_veiculo(fabrica_sessoes)
    with UnidadeDeTrabalhoSqlAlchemy(fabrica_sessoes) as uow:
        uow.vendas.adicionar(Venda.iniciar(veiculo=veiculo, comprador_id=uuid4(), agora=AGORA))
        uow.confirmar()

    veiculo.status = StatusVeiculo.DISPONIVEL  # força o cenário que a aplicação já bloqueia
    with UnidadeDeTrabalhoSqlAlchemy(fabrica_sessoes) as uow:
        uow.vendas.adicionar(Venda.iniciar(veiculo=veiculo, comprador_id=uuid4(), agora=AGORA))
        with pytest.raises(ConflitoConcorrencia):
            uow.confirmar()


def teste_decimal_e_fuso_preservados(fabrica_sessoes: sessionmaker[Session]) -> None:
    veiculo = gravar_veiculo(fabrica_sessoes)
    with UnidadeDeTrabalhoSqlAlchemy(fabrica_sessoes) as uow:
        gravado = uow.veiculos.obter(veiculo.id)
        varios = uow.veiculos.obter_varios([veiculo.id, uuid4()])
        vazio = uow.veiculos.obter_varios([])
    assert gravado is not None
    assert str(gravado.preco) == "25000.00"
    assert gravado.criado_em.tzinfo is not None
    assert list(varios) == [veiculo.id]
    assert vazio == {}
