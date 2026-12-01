import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

registro = logging.getLogger("http")


class ContextoRequisicao(BaseHTTPMiddleware):
    """Propaga o X-Request-ID e registra método, rota, status e duração de cada chamada."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        id_requisicao = request.headers.get("x-request-id") or uuid.uuid4().hex
        inicio = time.perf_counter()
        resposta = await call_next(request)
        duracao_ms = (time.perf_counter() - inicio) * 1000
        resposta.headers["X-Request-ID"] = id_requisicao
        if not request.url.path.endswith(("/saude/vivo", "/saude/pronto")):
            registro.info(
                "%s %s %s %.1fms id_requisicao=%s",
                request.method,
                request.url.path,
                resposta.status_code,
                duracao_ms,
                id_requisicao,
            )
        return resposta
