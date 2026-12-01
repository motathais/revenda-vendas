import json
import time
from uuid import uuid4

from fastapi.testclient import TestClient

from testes.conftest import SEGREDO_WEBHOOK
from testes.tokens import criar_token
from vendas.adaptadores.http.assinatura_webhook import assinar

ADMINISTRADOR = {"Authorization": f"Bearer {criar_token(uuid4(), 'ADMINISTRADOR')}"}


def cabecalhos_comprador() -> dict[str, str]:
    return {"Authorization": f"Bearer {criar_token(uuid4(), 'COMPRADOR')}"}


def cadastrar_veiculo(cliente: TestClient, preco: str, modelo: str = "Corolla") -> dict:
    resposta = cliente.post(
        "/veiculos",
        json={"marca": "Toyota", "modelo": modelo, "ano": 2022, "cor": "Prata", "preco": preco},
        headers=ADMINISTRADOR,
    )
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


def comprar(cliente: TestClient, veiculo_id: str, cabecalhos: dict[str, str]):
    return cliente.post("/compras", json={"veiculo_id": veiculo_id}, headers=cabecalhos)


def notificar_pagamento(cliente: TestClient, codigo_pagamento: str, status: str) -> dict:
    corpo = json.dumps({"codigo_pagamento": codigo_pagamento, "status": status}).encode()
    instante = str(int(time.time()))
    resposta = cliente.post(
        "/webhooks/pagamentos",
        content=corpo,
        headers={
            "Content-Type": "application/json",
            "X-Webhook-Instante": instante,
            "X-Webhook-Assinatura": assinar(SEGREDO_WEBHOOK, instante, corpo),
        },
    )
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


def teste_fluxo_completo_de_venda(cliente: TestClient) -> None:
    barato = cadastrar_veiculo(cliente, "45000", "Etios")
    caro = cadastrar_veiculo(cliente, "150000", "Hilux")
    medio = cadastrar_veiculo(cliente, "98000.50", "Yaris")

    disponiveis = cliente.get("/veiculos/disponiveis").json()
    assert [v["id"] for v in disponiveis["itens"]] == [barato["id"], medio["id"], caro["id"]]
    assert disponiveis["itens"][1]["preco"] == "98000.50"

    quem_compra = cabecalhos_comprador()
    resposta = comprar(cliente, medio["id"], quem_compra)
    assert resposta.status_code == 201
    compra = resposta.json()
    assert compra["status"] == "AGUARDANDO_PAGAMENTO"
    assert compra["veiculo"]["status"] == "RESERVADO"

    ids = [v["id"] for v in cliente.get("/veiculos/disponiveis").json()["itens"]]
    assert medio["id"] not in ids

    concluida = notificar_pagamento(cliente, compra["codigo_pagamento"], "aprovado")
    assert concluida["status"] == "CONCLUIDA"
    assert concluida["concluida_em"] is not None

    vendidos = cliente.get("/veiculos/vendidos").json()
    assert [v["id"] for v in vendidos["itens"]] == [medio["id"]]

    minhas = cliente.get("/compras", headers=quem_compra).json()
    assert minhas["total"] == 1 and minhas["itens"][0]["status"] == "CONCLUIDA"


def teste_vendidos_ordenados_por_preco(cliente: TestClient) -> None:
    for preco in ("80000", "20000", "50000"):
        veiculo = cadastrar_veiculo(cliente, preco)
        compra = comprar(cliente, veiculo["id"], cabecalhos_comprador()).json()
        notificar_pagamento(cliente, compra["codigo_pagamento"], "aprovado")
    precos = [v["preco"] for v in cliente.get("/veiculos/vendidos").json()["itens"]]
    assert precos == ["20000.00", "50000.00", "80000.00"]


def teste_permissoes(cliente: TestClient) -> None:
    dados = {"marca": "Fiat", "modelo": "Uno", "ano": 2010, "cor": "Azul", "preco": "1"}
    assert cliente.post("/veiculos", json=dados).status_code == 401
    proibido = cliente.post("/veiculos", json=dados, headers=cabecalhos_comprador())
    assert proibido.status_code == 403
    assert proibido.json()["erro"]["codigo"] == "acesso_negado"

    veiculo = cadastrar_veiculo(cliente, "10000")
    assert cliente.post("/compras", json={"veiculo_id": veiculo["id"]}).status_code == 401
    assert comprar(cliente, veiculo["id"], ADMINISTRADOR).status_code == 403


def teste_compra_dupla_retorna_409(cliente: TestClient) -> None:
    veiculo = cadastrar_veiculo(cliente, "30000")
    assert comprar(cliente, veiculo["id"], cabecalhos_comprador()).status_code == 201
    segunda = comprar(cliente, veiculo["id"], cabecalhos_comprador())
    assert segunda.status_code == 409
    assert segunda.json()["erro"]["codigo"] == "veiculo_indisponivel"


def teste_edicao_de_veiculo(cliente: TestClient) -> None:
    veiculo = cadastrar_veiculo(cliente, "30000")
    url = f"/veiculos/{veiculo['id']}"
    atualizado = cliente.patch(url, json={"preco": "28500", "cor": "Preto"}, headers=ADMINISTRADOR)
    assert atualizado.status_code == 200
    assert (atualizado.json()["preco"], atualizado.json()["cor"]) == ("28500.00", "Preto")
    assert cliente.get(url).json()["cor"] == "Preto"

    assert cliente.patch(url, json={}, headers=ADMINISTRADOR).status_code == 422
    assert cliente.patch(url, json={"preco": None}, headers=ADMINISTRADOR).status_code == 422
    assert cliente.patch(url, json={"ano": 1800}, headers=ADMINISTRADOR).status_code == 422
    inexistente = cliente.patch(f"/veiculos/{uuid4()}", json={"cor": "A"}, headers=ADMINISTRADOR)
    assert inexistente.status_code == 404

    comprar(cliente, veiculo["id"], cabecalhos_comprador())
    bloqueado = cliente.patch(url, json={"preco": "1000"}, headers=ADMINISTRADOR)
    assert bloqueado.status_code == 409
    assert bloqueado.json()["erro"]["codigo"] == "veiculo_nao_editavel"


def teste_cancelamento_e_pagamento_recusado(cliente: TestClient) -> None:
    quem_compra = cabecalhos_comprador()
    v1 = cadastrar_veiculo(cliente, "10000")
    v2 = cadastrar_veiculo(cliente, "20000")

    c1 = comprar(cliente, v1["id"], quem_compra).json()
    outro = cliente.post(f"/compras/{c1['id']}/cancelar", headers=cabecalhos_comprador())
    assert outro.status_code == 404
    cancelada = cliente.post(
        f"/compras/{c1['id']}/cancelar", json={"motivo": "Desisti"}, headers=quem_compra
    )
    assert cancelada.json()["status"] == "CANCELADA"
    assert cancelada.json()["motivo_cancelamento"] == "Desisti"

    c2 = comprar(cliente, v2["id"], quem_compra).json()
    assert notificar_pagamento(cliente, c2["codigo_pagamento"], "recusado")["status"] == "CANCELADA"

    disponiveis = {v["id"] for v in cliente.get("/veiculos/disponiveis").json()["itens"]}
    assert {v1["id"], v2["id"]} <= disponiveis

    assert cliente.get(f"/compras/{c2['id']}", headers=quem_compra).status_code == 200
    assert cliente.get(f"/compras/{c2['id']}", headers=ADMINISTRADOR).status_code == 200
    assert cliente.get(f"/compras/{c2['id']}", headers=cabecalhos_comprador()).status_code == 404


def teste_webhook_sem_assinatura_ou_adulterado(cliente: TestClient) -> None:
    veiculo = cadastrar_veiculo(cliente, "10000")
    compra = comprar(cliente, veiculo["id"], cabecalhos_comprador()).json()
    corpo = json.dumps({"codigo_pagamento": compra["codigo_pagamento"], "status": "aprovado"})
    corpo_bytes = corpo.encode()

    sem_assinatura = cliente.post(
        "/webhooks/pagamentos", content=corpo_bytes, headers={"Content-Type": "application/json"}
    )
    assert sem_assinatura.status_code == 401

    instante = str(int(time.time()))
    forjada = cliente.post(
        "/webhooks/pagamentos",
        content=corpo_bytes,
        headers={
            "Content-Type": "application/json",
            "X-Webhook-Instante": instante,
            "X-Webhook-Assinatura": assinar("segredo-errado", instante, corpo_bytes),
        },
    )
    assert forjada.status_code == 401
    assert cliente.get(f"/veiculos/{veiculo['id']}").json()["status"] == "RESERVADO"


def teste_validacoes_e_paginacao(cliente: TestClient) -> None:
    invalido = cliente.post(
        "/veiculos",
        json={"marca": "", "modelo": "X", "ano": 2020, "cor": "A", "preco": "-1"},
        headers=ADMINISTRADOR,
    )
    assert invalido.status_code == 422
    assert invalido.json()["erro"]["codigo"] == "erro_validacao"
    futuro = cliente.post(
        "/veiculos",
        json={"marca": "A", "modelo": "B", "ano": 2999, "cor": "C", "preco": "10"},
        headers=ADMINISTRADOR,
    )
    assert futuro.status_code == 422
    assert futuro.json()["erro"]["codigo"] == "dados_veiculo_invalidos"

    for preco in ("3", "1", "2"):
        cadastrar_veiculo(cliente, preco)
    pagina = cliente.get("/veiculos/disponiveis", params={"limite": 2, "deslocamento": 1}).json()
    assert [v["preco"] for v in pagina["itens"]] == ["2.00", "3.00"]
    assert pagina["total"] == 3
    assert cliente.get("/veiculos/disponiveis", params={"limite": 500}).status_code == 422
    assert cliente.get(f"/veiculos/{uuid4()}").status_code == 404


def teste_token_invalido_e_saude(cliente: TestClient) -> None:
    invalido = cliente.get("/compras", headers={"Authorization": "Bearer lixo"})
    assert invalido.status_code == 401
    assert invalido.json()["erro"]["codigo"] == "token_invalido"
    assert cliente.get("/saude/vivo").json() == {"status": "ok"}
    assert cliente.get("/saude/pronto").json() == {"status": "ok", "banco": "ok"}
