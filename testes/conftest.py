from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from testes.tokens import AUDIENCIA, CHAVE_PUBLICA, EMISSOR
from vendas.adaptadores.autenticacao.verificador_jwt import VerificadorJwt
from vendas.adaptadores.persistencia.modelos import Base
from vendas.infraestrutura.configuracao import Configuracao
from vendas.principal import criar_app

SEGREDO_WEBHOOK = "segredo-de-teste"


@pytest.fixture
def engine() -> Iterator[Engine]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def fabrica_sessoes(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def cliente(fabrica_sessoes: sessionmaker[Session]) -> Iterator[TestClient]:
    """Aplicação completa: banco SQLite em memória e validação real de JWT (RS256).

    A única diferença para produção é a origem da chave pública: aqui ela é entregue
    diretamente, em vez de ser buscada no endpoint JWKS do serviço de identidade.
    """
    configuracao = Configuracao(
        ambiente="teste", segredo_webhook_pagamento=SecretStr(SEGREDO_WEBHOOK)
    )
    verificador = VerificadorJwt(lambda _: CHAVE_PUBLICA, emissor=EMISSOR, audiencia=AUDIENCIA)
    app = criar_app(configuracao, fabrica_sessoes, verificador)
    with TestClient(app) as cliente_teste:
        yield cliente_teste
