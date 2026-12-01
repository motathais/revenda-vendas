"""Validação dos tokens emitidos pelo serviço de identidade.

O serviço de vendas não tem acesso ao banco de identidade nem a segredos
compartilhados. Ele busca a chave pública no endpoint JWKS do serviço de identidade
(com cache) e confere assinatura, emissor, audiência e validade de cada token.

O papel do usuário é lido da claim "papel". Se a identidade um dia for trocada por
Cognito, Auth0 ou Keycloak, é aqui que essa leitura precisa ser ajustada, porque
cada provedor guarda o papel em um campo diferente do token.
"""

from collections.abc import Callable
from typing import Any
from uuid import UUID

import jwt
from jwt import PyJWKClient, PyJWKClientConnectionError

from vendas.aplicacao.portas import Papel, Solicitante
from vendas.dominio.erros import DependenciaIndisponivel, TokenInvalido

_ALGORITMOS = ["RS256"]

ResolvedorChave = Callable[[str], Any]


class VerificadorJwt:
    def __init__(self, resolver_chave: ResolvedorChave, *, emissor: str, audiencia: str) -> None:
        self._resolver_chave = resolver_chave
        self._emissor = emissor
        self._audiencia = audiencia

    @classmethod
    def a_partir_do_jwks(cls, url_jwks: str, *, emissor: str, audiencia: str) -> "VerificadorJwt":
        cliente = PyJWKClient(url_jwks, cache_keys=True, lifespan=300, timeout=5)

        def resolver(token: str) -> Any:
            return cliente.get_signing_key_from_jwt(token).key

        return cls(resolver, emissor=emissor, audiencia=audiencia)

    def verificar(self, token: str) -> Solicitante:
        try:
            chave = self._resolver_chave(token)
            claims = jwt.decode(
                token,
                chave,
                algorithms=_ALGORITMOS,
                audience=self._audiencia,
                issuer=self._emissor,
                options={"require": ["exp", "iat", "sub", "iss", "aud"]},
            )
            return Solicitante(sujeito=UUID(claims["sub"]), papel=Papel(claims["papel"]))
        except PyJWKClientConnectionError as erro:
            raise DependenciaIndisponivel(
                "Serviço de identidade indisponível para validar o token."
            ) from erro
        except (jwt.PyJWTError, KeyError, ValueError) as erro:
            raise TokenInvalido() from erro
