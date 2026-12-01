from decimal import Decimal
from uuid import uuid4

import pytest

from testes.dubles import RelogioFixo, UnidadeDeTrabalhoEmMemoria
from vendas.aplicacao.casos_de_uso.compras import (
    CancelarCompra,
    ComprarVeiculo,
    ListarCompras,
    ObterCompra,
    ProcessarNotificacaoPagamento,
)
from vendas.aplicacao.casos_de_uso.veiculos import (
    AtualizarVeiculo,
    CadastrarVeiculo,
    ListarVeiculosPorStatus,
    ObterVeiculo,
)
from vendas.aplicacao.dtos import (
    AtualizacaoVeiculoEntrada,
    CadastroVeiculoEntrada,
    ResultadoPagamento,
)
from vendas.aplicacao.portas import Papel, Solicitante
from vendas.dominio.erros import (
    AcessoNegado,
    CompraNaoEncontrada,
    ConflitoConcorrencia,
    TransicaoInvalida,
    VeiculoIndisponivel,
    VeiculoNaoEncontrado,
)
from vendas.dominio.veiculo import StatusVeiculo
from vendas.dominio.venda import Venda

ADMINISTRADOR = Solicitante(sujeito=uuid4(), papel=Papel.ADMINISTRADOR)


def comprador() -> Solicitante:
    return Solicitante(sujeito=uuid4(), papel=Papel.COMPRADOR)


@pytest.fixture
def uow() -> UnidadeDeTrabalhoEmMemoria:
    return UnidadeDeTrabalhoEmMemoria()


@pytest.fixture
def relogio() -> RelogioFixo:
    return RelogioFixo()


def adicionar_veiculo(uow, relogio, preco: str = "50000", modelo: str = "Onix"):
    return CadastrarVeiculo(uow, relogio).executar(
        CadastroVeiculoEntrada(
            marca="Chevrolet", modelo=modelo, ano=2021, cor="Branco", preco=Decimal(preco)
        )
    )


class TesteCasosDeUsoVeiculos:
    def teste_cadastro_e_consulta(self, uow, relogio) -> None:
        criado = adicionar_veiculo(uow, relogio)
        assert criado.status == "DISPONIVEL"
        assert ObterVeiculo(uow).executar(criado.id) == criado

    def teste_consulta_inexistente(self, uow) -> None:
        with pytest.raises(VeiculoNaoEncontrado):
            ObterVeiculo(uow).executar(uuid4())

    def teste_edicao(self, uow, relogio) -> None:
        criado = adicionar_veiculo(uow, relogio)
        atualizado = AtualizarVeiculo(uow, relogio).executar(
            criado.id, AtualizacaoVeiculoEntrada(preco=Decimal("45000"))
        )
        assert atualizado.preco == Decimal("45000.00")
        assert uow.veiculos.itens[criado.id].versao == 2

    def teste_edicao_inexistente(self, uow, relogio) -> None:
        with pytest.raises(VeiculoNaoEncontrado):
            AtualizarVeiculo(uow, relogio).executar(uuid4(), AtualizacaoVeiculoEntrada(cor="Azul"))

    def teste_listagem_ordenada_por_preco_crescente(self, uow, relogio) -> None:
        for preco in ("90000", "30000", "60000"):
            adicionar_veiculo(uow, relogio, preco)
        pagina = ListarVeiculosPorStatus(uow).executar(
            StatusVeiculo.DISPONIVEL, limite=10, deslocamento=0
        )
        assert [v.preco for v in pagina.itens] == [
            Decimal("30000.00"),
            Decimal("60000.00"),
            Decimal("90000.00"),
        ]
        assert pagina.total == 3
        segunda = ListarVeiculosPorStatus(uow).executar(
            StatusVeiculo.DISPONIVEL, limite=1, deslocamento=1
        )
        assert [v.preco for v in segunda.itens] == [Decimal("60000.00")]


class TesteFluxoDeCompra:
    def teste_compra_aprovada_de_ponta_a_ponta(self, uow, relogio) -> None:
        veiculo = adicionar_veiculo(uow, relogio)
        quem_compra = comprador()

        compra = ComprarVeiculo(uow, relogio).executar(quem_compra, veiculo.id)
        assert compra.status == "AGUARDANDO_PAGAMENTO"
        assert compra.comprador_id == quem_compra.sujeito
        assert uow.veiculos.itens[veiculo.id].status is StatusVeiculo.RESERVADO

        concluida = ProcessarNotificacaoPagamento(uow, relogio).executar(
            compra.codigo_pagamento, ResultadoPagamento.APROVADO
        )
        assert concluida.status == "CONCLUIDA"
        assert concluida.veiculo is not None and concluida.veiculo.status == "VENDIDO"

        vendidos = ListarVeiculosPorStatus(uow).executar(StatusVeiculo.VENDIDO, 10, 0)
        assert [v.id for v in vendidos.itens] == [veiculo.id]
        disponiveis = ListarVeiculosPorStatus(uow).executar(StatusVeiculo.DISPONIVEL, 10, 0)
        assert disponiveis.total == 0

    def teste_pagamento_recusado_libera_veiculo(self, uow, relogio) -> None:
        veiculo = adicionar_veiculo(uow, relogio)
        compra = ComprarVeiculo(uow, relogio).executar(comprador(), veiculo.id)
        resultado = ProcessarNotificacaoPagamento(uow, relogio).executar(
            compra.codigo_pagamento, ResultadoPagamento.RECUSADO
        )
        assert resultado.status == "CANCELADA"
        assert uow.veiculos.itens[veiculo.id].status is StatusVeiculo.DISPONIVEL

    def teste_notificacao_repetida_e_idempotente(self, uow, relogio) -> None:
        veiculo = adicionar_veiculo(uow, relogio)
        compra = ComprarVeiculo(uow, relogio).executar(comprador(), veiculo.id)
        processar = ProcessarNotificacaoPagamento(uow, relogio)
        processar.executar(compra.codigo_pagamento, ResultadoPagamento.APROVADO)
        confirmacoes = uow.confirmacoes
        de_novo = processar.executar(compra.codigo_pagamento, ResultadoPagamento.APROVADO)
        assert de_novo.status == "CONCLUIDA"
        assert uow.confirmacoes == confirmacoes

    def teste_notificacao_contraditoria_e_recusada(self, uow, relogio) -> None:
        veiculo = adicionar_veiculo(uow, relogio)
        compra = ComprarVeiculo(uow, relogio).executar(comprador(), veiculo.id)
        processar = ProcessarNotificacaoPagamento(uow, relogio)
        processar.executar(compra.codigo_pagamento, ResultadoPagamento.APROVADO)
        with pytest.raises(TransicaoInvalida):
            processar.executar(compra.codigo_pagamento, ResultadoPagamento.RECUSADO)

    def teste_codigo_de_pagamento_inexistente(self, uow, relogio) -> None:
        with pytest.raises(CompraNaoEncontrada):
            ProcessarNotificacaoPagamento(uow, relogio).executar(
                "nao-existe", ResultadoPagamento.APROVADO
            )

    def teste_segunda_compra_do_mesmo_veiculo_e_recusada(self, uow, relogio) -> None:
        veiculo = adicionar_veiculo(uow, relogio)
        ComprarVeiculo(uow, relogio).executar(comprador(), veiculo.id)
        with pytest.raises(VeiculoIndisponivel):
            ComprarVeiculo(uow, relogio).executar(comprador(), veiculo.id)

    def teste_compras_simultaneas_apenas_uma_vence(self, uow, relogio) -> None:
        """Simula duas requisições que leram o veículo antes de qualquer gravação."""
        veiculo = adicionar_veiculo(uow, relogio)
        copia_desatualizada = uow.veiculos.obter(veiculo.id)

        ComprarVeiculo(uow, relogio).executar(comprador(), veiculo.id)

        assert copia_desatualizada is not None
        Venda.iniciar(veiculo=copia_desatualizada, comprador_id=uuid4(), agora=relogio.agora())
        with pytest.raises(ConflitoConcorrencia):
            uow.veiculos.salvar(copia_desatualizada)

    def teste_administrador_nao_compra(self, uow, relogio) -> None:
        veiculo = adicionar_veiculo(uow, relogio)
        with pytest.raises(AcessoNegado):
            ComprarVeiculo(uow, relogio).executar(ADMINISTRADOR, veiculo.id)

    def teste_compra_de_veiculo_inexistente(self, uow, relogio) -> None:
        with pytest.raises(VeiculoNaoEncontrado):
            ComprarVeiculo(uow, relogio).executar(comprador(), uuid4())


class TesteConsultaECancelamentoDeCompras:
    def teste_comprador_so_ve_as_proprias_compras(self, uow, relogio) -> None:
        alice, bruno = comprador(), comprador()
        compra_alice = ComprarVeiculo(uow, relogio).executar(
            alice, adicionar_veiculo(uow, relogio).id
        )
        ComprarVeiculo(uow, relogio).executar(
            bruno, adicionar_veiculo(uow, relogio, modelo="Tracker").id
        )

        assert ListarCompras(uow).executar(alice, 10, 0).total == 1
        assert ListarCompras(uow).executar(ADMINISTRADOR, 10, 0).total == 2
        assert ObterCompra(uow).executar(alice, compra_alice.id).id == compra_alice.id
        assert ObterCompra(uow).executar(ADMINISTRADOR, compra_alice.id).id == compra_alice.id
        with pytest.raises(CompraNaoEncontrada):
            ObterCompra(uow).executar(bruno, compra_alice.id)

    def teste_cancelamento_pelo_comprador(self, uow, relogio) -> None:
        quem_compra = comprador()
        veiculo = adicionar_veiculo(uow, relogio)
        compra = ComprarVeiculo(uow, relogio).executar(quem_compra, veiculo.id)
        cancelada = CancelarCompra(uow, relogio).executar(quem_compra, compra.id, None)
        assert cancelada.status == "CANCELADA"
        assert cancelada.motivo_cancelamento == "Cancelada pelo comprador"
        assert uow.veiculos.itens[veiculo.id].status is StatusVeiculo.DISPONIVEL

    def teste_cancelamento_pelo_administrador_com_motivo(self, uow, relogio) -> None:
        compra = ComprarVeiculo(uow, relogio).executar(
            comprador(), adicionar_veiculo(uow, relogio).id
        )
        cancelada = CancelarCompra(uow, relogio).executar(
            ADMINISTRADOR, compra.id, "Documentação pendente"
        )
        assert cancelada.motivo_cancelamento == "Documentação pendente"

    def teste_outro_comprador_nao_cancela(self, uow, relogio) -> None:
        compra = ComprarVeiculo(uow, relogio).executar(
            comprador(), adicionar_veiculo(uow, relogio).id
        )
        with pytest.raises(CompraNaoEncontrada):
            CancelarCompra(uow, relogio).executar(comprador(), compra.id, None)
