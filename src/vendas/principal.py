"""Ponto de entrada do serviço de vendas.

Execução: uvicorn --factory vendas.principal:criar_app
"""

from fastapi import FastAPI
from sqlalchemy.orm import Session, sessionmaker

from vendas.adaptadores.http.contexto_requisicao import ContextoRequisicao
from vendas.adaptadores.http.erros import registrar_tratadores_erro
from vendas.adaptadores.http.rotas import (
    roteador_compras,
    roteador_saude,
    roteador_veiculos,
    roteador_webhooks,
)
from vendas.adaptadores.persistencia.banco import criar_engine, criar_fabrica_sessoes
from vendas.aplicacao.portas import VerificadorToken
from vendas.infraestrutura.configuracao import Configuracao, obter_configuracao
from vendas.infraestrutura.conteiner import Conteiner
from vendas.infraestrutura.registro_log import configurar_log


def criar_app(
    configuracao: Configuracao | None = None,
    fabrica_sessoes: sessionmaker[Session] | None = None,
    verificador_token: VerificadorToken | None = None,
) -> FastAPI:
    configuracao = configuracao or obter_configuracao()
    configurar_log(configuracao.nivel_log)

    if fabrica_sessoes is None:
        fabrica_sessoes = criar_fabrica_sessoes(criar_engine(configuracao.url_banco))

    app = FastAPI(
        title="Revenda de Veículos | Serviço de Vendas",
        description=(
            "Catálogo de veículos, compra e efetivação da compra. Os compradores são "
            "autenticados pelo serviço de identidade (token JWT); este serviço guarda "
            "apenas o identificador do comprador."
        ),
        version="1.0.0",
        redoc_url=None,
    )
    app.state.conteiner = Conteiner(configuracao, fabrica_sessoes, verificador_token)
    app.add_middleware(ContextoRequisicao)
    registrar_tratadores_erro(app)
    for roteador in (roteador_veiculos, roteador_compras, roteador_webhooks, roteador_saude):
        app.include_router(roteador)
    return app
