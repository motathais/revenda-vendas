from typing import Annotated

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from vendas.adaptadores.http.assinatura_webhook import verificar_assinatura
from vendas.aplicacao.portas import Solicitante
from vendas.dominio.erros import AcessoNegado, TokenInvalido
from vendas.infraestrutura.conteiner import Conteiner

_bearer = HTTPBearer(auto_error=False, description="Token obtido em POST /identidade/login")


def obter_conteiner(requisicao: Request) -> Conteiner:
    conteiner: Conteiner = requisicao.app.state.conteiner
    return conteiner


ConteinerDep = Annotated[Conteiner, Depends(obter_conteiner)]


def obter_solicitante(
    conteiner: ConteinerDep,
    credenciais: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Solicitante:
    if credenciais is None or credenciais.scheme.lower() != "bearer":
        raise TokenInvalido()
    return conteiner.verificador_token.verificar(credenciais.credentials)


def exigir_administrador(
    solicitante: Annotated[Solicitante, Depends(obter_solicitante)],
) -> Solicitante:
    if not solicitante.e_administrador:
        raise AcessoNegado("Operação restrita à equipe da revenda.")
    return solicitante


SolicitanteAtual = Annotated[Solicitante, Depends(obter_solicitante)]
AdministradorAtual = Annotated[Solicitante, Depends(exigir_administrador)]


async def verificar_webhook(
    requisicao: Request,
    conteiner: ConteinerDep,
    x_webhook_instante: Annotated[str | None, Header()] = None,
    x_webhook_assinatura: Annotated[str | None, Header()] = None,
) -> None:
    verificar_assinatura(
        segredo=conteiner.configuracao.segredo_webhook_pagamento.get_secret_value(),
        instante=x_webhook_instante,
        assinatura=x_webhook_assinatura,
        corpo=await requisicao.body(),
        tolerancia_segundos=conteiner.configuracao.tolerancia_webhook_segundos,
    )
