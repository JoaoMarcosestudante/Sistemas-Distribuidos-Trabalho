# -*- coding: utf-8 -*-
"""
Consolidação das respostas das empresas (mesma regra do agregador do
Trabalho 1: junta as viagens, ordena por preço e destaca a mais econômica),
agora com a indicação explícita de RESULTADO PARCIAL.
"""

STATUS_SERVICO = {
    "ok": "respondeu",
    "erro_negocio": "respondeu",
    "timeout": "timeout",
    "erro_comunicacao": "fora_do_ar",
    "indisponivel": "indisponivel",
    "erro_servico": "erro",
    "resposta_invalida": "erro",
    "circuito_aberto": "circuito_aberto",
    "sobrecarga_backend": "erro",
}

DESCRICAO_FALHA = {
    "timeout": "não respondeu dentro do tempo limite",
    "fora_do_ar": "está fora do ar (conexão recusada)",
    "indisponivel": "informou indisponibilidade (HTTP 503)",
    "erro": "retornou um erro inesperado",
    "circuito_aberto": "está temporariamente bloqueada pelo Circuit Breaker após falhas recorrentes",
}


def viagem_valida(v):
    if not isinstance(v, dict):
        return False
    try:
        float(v["preco"])
        int(v["duracao_min"])
        return all(isinstance(v[c], str) for c in ("id", "saida", "chegada"))
    except (KeyError, TypeError, ValueError):
        return False


def consolidar(consulta, modo, resultados, tempo_total_ms, consulta_id):
    viagens, servicos, avisos = [], [], []
    for r in resultados:
        status = STATUS_SERVICO.get(r.categoria, "erro")
        detalhe = r.resumo()
        detalhe["status"] = status
        detalhe["quantidade_viagens"] = 0
        if r.categoria == "ok":
            for v in (r.corpo or {}).get("viagens", []):
                if viagem_valida(v):
                    viagens.append(dict(v, empresa_id=r.servico["id"], empresa=r.servico["nome"],
                                        preco=round(float(v["preco"]), 2), duracao_min=int(v["duracao_min"])))
                    detalhe["quantidade_viagens"] += 1
        elif r.categoria == "erro_negocio":
            avisos.append("{} recusou a consulta: {}".format(r.servico["nome"], r.mensagem))
        else:
            avisos.append("{} {} — {}".format(r.servico["nome"], DESCRICAO_FALHA.get(status, "falhou"), r.mensagem))
        servicos.append(detalhe)

    viagens.sort(key=lambda v: (v["preco"], v["saida"]))
    responderam = sum(1 for s in servicos if s["status"] == "respondeu")
    total = len(servicos)
    if responderam == total:
        status_geral = "completo"
    elif responderam == 0:
        status_geral = "falha"
    else:
        status_geral = "parcial"

    mais_rapida = min(viagens, key=lambda v: (v["duracao_min"], v["preco"])) if viagens else None
    return {
        "consulta_id": consulta_id,
        "status": status_geral,
        "parcial": status_geral == "parcial",
        "consulta": dict(consulta, modo=modo),
        "viagens": viagens,
        "total_viagens": len(viagens),
        "mais_economica": viagens[0] if viagens else None,
        "mais_rapida": mais_rapida,
        "servicos": servicos,
        "resumo": {"consultados": total, "responderam": responderam, "falharam": total - responderam},
        "avisos": avisos,
        "tempo_total_ms": tempo_total_ms,
    }
