from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse

from vendas.adaptadores.http.dependencias import (
    AdministradorAtual,
    ConteinerDep,
    SolicitanteAtual,
    verificar_webhook,
)
from vendas.adaptadores.http.esquemas import (
    CancelamentoRequisicao,
    CompraRequisicao,
    CompraResposta,
    NotificacaoPagamentoRequisicao,
    PaginaComprasResposta,
    PaginaVeiculosResposta,
    VeiculoAtualizacaoRequisicao,
    VeiculoCadastroRequisicao,
    VeiculoResposta,
)
from vendas.adaptadores.persistencia.banco import banco_disponivel
from vendas.aplicacao.dtos import AtualizacaoVeiculoEntrada, CadastroVeiculoEntrada
from vendas.dominio.veiculo import StatusVeiculo

Limite = Annotated[int, Query(ge=1, le=100, description="Itens por página")]
Deslocamento = Annotated[int, Query(ge=0, description="Quantidade de itens a pular")]

roteador_veiculos = APIRouter(prefix="/veiculos", tags=["Veículos"])
roteador_compras = APIRouter(prefix="/compras", tags=["Compras"])
roteador_webhooks = APIRouter(prefix="/webhooks", tags=["Webhooks"])
roteador_saude = APIRouter(prefix="/saude", tags=["Saúde"])


# ---------------------------------------------------------------- Veículos


@roteador_veiculos.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=VeiculoResposta,
    summary="Cadastra um veículo para venda (ADMINISTRADOR)",
)
def cadastrar_veiculo(
    corpo: VeiculoCadastroRequisicao, _: AdministradorAtual, conteiner: ConteinerDep
) -> VeiculoResposta:
    saida = conteiner.cadastrar_veiculo().executar(CadastroVeiculoEntrada(**corpo.model_dump()))
    return VeiculoResposta(**asdict(saida))


@roteador_veiculos.get(
    "/disponiveis",
    response_model=PaginaVeiculosResposta,
    summary="Veículos à venda, do mais barato para o mais caro",
)
def listar_disponiveis(
    conteiner: ConteinerDep, limite: Limite = 20, deslocamento: Deslocamento = 0
) -> PaginaVeiculosResposta:
    pagina = conteiner.listar_veiculos().executar(StatusVeiculo.DISPONIVEL, limite, deslocamento)
    return PaginaVeiculosResposta(**asdict(pagina))


@roteador_veiculos.get(
    "/vendidos",
    response_model=PaginaVeiculosResposta,
    summary="Veículos vendidos, do mais barato para o mais caro",
)
def listar_vendidos(
    conteiner: ConteinerDep, limite: Limite = 20, deslocamento: Deslocamento = 0
) -> PaginaVeiculosResposta:
    pagina = conteiner.listar_veiculos().executar(StatusVeiculo.VENDIDO, limite, deslocamento)
    return PaginaVeiculosResposta(**asdict(pagina))


@roteador_veiculos.get(
    "/{veiculo_id}", response_model=VeiculoResposta, summary="Detalha um veículo"
)
def obter_veiculo(veiculo_id: UUID, conteiner: ConteinerDep) -> VeiculoResposta:
    return VeiculoResposta(**asdict(conteiner.obter_veiculo().executar(veiculo_id)))


@roteador_veiculos.patch(
    "/{veiculo_id}",
    response_model=VeiculoResposta,
    summary="Edita dados de um veículo disponível (ADMINISTRADOR)",
)
def atualizar_veiculo(
    veiculo_id: UUID,
    corpo: VeiculoAtualizacaoRequisicao,
    _: AdministradorAtual,
    conteiner: ConteinerDep,
) -> VeiculoResposta:
    dados = AtualizacaoVeiculoEntrada(**corpo.model_dump(exclude_unset=True))
    return VeiculoResposta(**asdict(conteiner.atualizar_veiculo().executar(veiculo_id, dados)))


# ---------------------------------------------------------------- Compras


@roteador_compras.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=CompraResposta,
    summary="Inicia a compra de um veículo (comprador cadastrado)",
    description=(
        "Reserva o veículo e devolve o codigo_pagamento. A compra é efetivada quando o "
        "meio de pagamento confirma a aprovação em POST /webhooks/pagamentos."
    ),
)
def comprar(
    corpo: CompraRequisicao, solicitante: SolicitanteAtual, conteiner: ConteinerDep
) -> CompraResposta:
    saida = conteiner.comprar_veiculo().executar(solicitante, corpo.veiculo_id)
    return CompraResposta(**asdict(saida))


@roteador_compras.get(
    "",
    response_model=PaginaComprasResposta,
    summary="Lista compras (comprador vê as suas, ADMINISTRADOR vê todas)",
)
def listar_compras(
    solicitante: SolicitanteAtual,
    conteiner: ConteinerDep,
    limite: Limite = 20,
    deslocamento: Deslocamento = 0,
) -> PaginaComprasResposta:
    pagina = conteiner.listar_compras().executar(solicitante, limite, deslocamento)
    return PaginaComprasResposta(**asdict(pagina))


@roteador_compras.get("/{compra_id}", response_model=CompraResposta, summary="Detalha uma compra")
def obter_compra(
    compra_id: UUID, solicitante: SolicitanteAtual, conteiner: ConteinerDep
) -> CompraResposta:
    return CompraResposta(**asdict(conteiner.obter_compra().executar(solicitante, compra_id)))


@roteador_compras.post(
    "/{compra_id}/cancelar",
    response_model=CompraResposta,
    summary="Cancela uma compra pendente e libera o veículo",
)
def cancelar_compra(
    compra_id: UUID,
    solicitante: SolicitanteAtual,
    conteiner: ConteinerDep,
    corpo: CancelamentoRequisicao | None = None,
) -> CompraResposta:
    motivo = corpo.motivo if corpo else None
    saida = conteiner.cancelar_compra().executar(solicitante, compra_id, motivo)
    return CompraResposta(**asdict(saida))


# ---------------------------------------------------------------- Webhooks


@roteador_webhooks.post(
    "/pagamentos",
    response_model=CompraResposta,
    dependencies=[Depends(verificar_webhook)],
    summary="Notificação do meio de pagamento (efetiva ou cancela a compra)",
    description=(
        "Chamado pelo meio de pagamento. Exige os cabeçalhos X-Webhook-Instante e "
        "X-Webhook-Assinatura (HMAC-SHA256 de '<instante>.<corpo>' com o segredo "
        "compartilhado). Reenvios da mesma notificação são aceitos sem efeito colateral."
    ),
)
def notificacao_pagamento(
    corpo: NotificacaoPagamentoRequisicao, conteiner: ConteinerDep
) -> CompraResposta:
    saida = conteiner.processar_pagamento().executar(corpo.codigo_pagamento, corpo.status)
    return CompraResposta(**asdict(saida))


# ---------------------------------------------------------------- Saúde


@roteador_saude.get("/vivo", summary="Processo está de pé")
def vivo() -> dict[str, str]:
    return {"status": "ok"}


@roteador_saude.get("/pronto", summary="Serviço pronto para receber tráfego")
def pronto(conteiner: ConteinerDep) -> JSONResponse:
    if banco_disponivel(conteiner.fabrica_sessoes):
        return JSONResponse({"status": "ok", "banco": "ok"})
    return JSONResponse({"status": "degradado", "banco": "indisponivel"}, status_code=503)
