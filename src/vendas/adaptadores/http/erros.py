"""Tradução de erros para respostas HTTP com formato único.

Todas as respostas de erro seguem o formato {"erro": {"codigo", "mensagem"}}, o que
facilita o tratamento no frontend. O status é escolhido pela família do erro de
domínio, e não por cada erro individual.
"""

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from vendas.dominio.erros import (
    AcessoNegado,
    DependenciaIndisponivel,
    ErroAutenticacao,
    ErroConflito,
    ErroDominio,
    ErroNaoEncontrado,
    ErroValidacao,
)

registro = logging.getLogger(__name__)

_STATUS_POR_ERRO: list[tuple[type[ErroDominio], int]] = [
    (ErroValidacao, status.HTTP_422_UNPROCESSABLE_CONTENT),
    (ErroConflito, status.HTTP_409_CONFLICT),
    (ErroAutenticacao, status.HTTP_401_UNAUTHORIZED),
    (AcessoNegado, status.HTTP_403_FORBIDDEN),
    (ErroNaoEncontrado, status.HTTP_404_NOT_FOUND),
    (DependenciaIndisponivel, status.HTTP_503_SERVICE_UNAVAILABLE),
]


def _corpo(codigo: str, mensagem: str, detalhes: object | None = None) -> dict[str, object]:
    erro: dict[str, object] = {"codigo": codigo, "mensagem": mensagem}
    if detalhes is not None:
        erro["detalhes"] = detalhes
    return {"erro": erro}


def registrar_tratadores_erro(app: FastAPI) -> None:
    @app.exception_handler(ErroDominio)
    async def tratar_erro_dominio(_: Request, erro: ErroDominio) -> JSONResponse:
        codigo_http = next(
            (codigo for tipo, codigo in _STATUS_POR_ERRO if isinstance(erro, tipo)),
            status.HTTP_400_BAD_REQUEST,
        )
        cabecalhos = {"WWW-Authenticate": "Bearer"} if codigo_http == 401 else None
        return JSONResponse(
            _corpo(erro.codigo, erro.mensagem), status_code=codigo_http, headers=cabecalhos
        )

    @app.exception_handler(RequestValidationError)
    async def tratar_validacao(_: Request, erro: RequestValidationError) -> JSONResponse:
        detalhes = [
            {"campo": ".".join(str(p) for p in item["loc"][1:]), "mensagem": item["msg"]}
            for item in erro.errors()
        ]
        return JSONResponse(
            _corpo("erro_validacao", "Dados de entrada inválidos.", detalhes),
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    @app.exception_handler(StarletteHTTPException)
    async def tratar_http(_: Request, erro: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            _corpo("erro_http", str(erro.detail)),
            status_code=erro.status_code,
            headers=getattr(erro, "headers", None),
        )

    @app.exception_handler(Exception)
    async def tratar_inesperado(_: Request, erro: Exception) -> JSONResponse:
        registro.exception("Erro inesperado", exc_info=erro)
        return JSONResponse(
            _corpo("erro_interno", "Erro interno."),
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
