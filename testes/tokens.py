"""Emissão de tokens de teste no mesmo formato do serviço de identidade."""

import time
from uuid import UUID

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

EMISSOR = "revenda-identidade"
AUDIENCIA = "revenda-api"

CHAVE_PRIVADA = rsa.generate_private_key(public_exponent=65537, key_size=2048)
CHAVE_PUBLICA = CHAVE_PRIVADA.public_key()
OUTRA_CHAVE = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def criar_token(
    sujeito: UUID,
    papel: str = "COMPRADOR",
    *,
    emissor: str = EMISSOR,
    audiencia: str = AUDIENCIA,
    validade: int = 300,
    chave: rsa.RSAPrivateKey = CHAVE_PRIVADA,
) -> str:
    agora = int(time.time())
    conteudo = {
        "iss": emissor,
        "aud": audiencia,
        "sub": str(sujeito),
        "papel": papel,
        "iat": agora,
        "nbf": agora,
        "exp": agora + validade,
    }
    return jwt.encode(conteudo, chave, algorithm="RS256")
