"""Erros de domínio do contexto de Vendas.

As classes base agrupam os erros por natureza. A camada HTTP traduz cada família
para um status (422, 409, 404, 403, 401, 503) sem conhecer os erros individuais.
"""


class ErroDominio(Exception):
    codigo = "erro_dominio"

    def __init__(self, mensagem: str) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem


class ErroValidacao(ErroDominio):
    codigo = "erro_validacao"


class DadosVeiculoInvalidos(ErroValidacao):
    codigo = "dados_veiculo_invalidos"


class ErroConflito(ErroDominio):
    codigo = "conflito"


class VeiculoIndisponivel(ErroConflito):
    codigo = "veiculo_indisponivel"

    def __init__(self) -> None:
        super().__init__("Veículo não está disponível para venda.")


class VeiculoNaoEditavel(ErroConflito):
    codigo = "veiculo_nao_editavel"

    def __init__(self) -> None:
        super().__init__("Somente veículos disponíveis podem ser editados.")


class TransicaoInvalida(ErroConflito):
    codigo = "transicao_invalida"


class ConflitoConcorrencia(ErroConflito):
    codigo = "conflito_concorrencia"

    def __init__(self) -> None:
        super().__init__("O registro foi alterado por outra operação. Tente novamente.")


class ErroNaoEncontrado(ErroDominio):
    codigo = "nao_encontrado"


class VeiculoNaoEncontrado(ErroNaoEncontrado):
    codigo = "veiculo_nao_encontrado"

    def __init__(self) -> None:
        super().__init__("Veículo não encontrado.")


class CompraNaoEncontrada(ErroNaoEncontrado):
    codigo = "compra_nao_encontrada"

    def __init__(self) -> None:
        super().__init__("Compra não encontrada.")


class ErroAutenticacao(ErroDominio):
    codigo = "nao_autenticado"


class TokenInvalido(ErroAutenticacao):
    codigo = "token_invalido"

    def __init__(self) -> None:
        super().__init__("Token de acesso ausente, inválido ou expirado.")


class AssinaturaInvalida(ErroAutenticacao):
    codigo = "assinatura_invalida"

    def __init__(self) -> None:
        super().__init__("Assinatura do webhook inválida ou expirada.")


class AcessoNegado(ErroDominio):
    codigo = "acesso_negado"

    def __init__(self, mensagem: str = "Acesso não permitido para este perfil.") -> None:
        super().__init__(mensagem)


class DependenciaIndisponivel(ErroDominio):
    codigo = "dependencia_indisponivel"
