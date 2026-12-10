"""
Gera um lote de formularios sinteticos de "Avaliacao de Transicao de Nivel
de Cuidado" -- dado ficticio, estrutura propria do TCC, sem nenhum vinculo
com template/dado real de empresa nenhuma.

Cobre os 3 sentidos de transicao (Manter / Desescalonar / Escalonar), com
os criterios coerentes com cada sentido, pra a camada Ouro conseguir
calcular o indicador de "transicao recomendada vs realizada".
"""
import json
import random
import uuid
from datetime import datetime, timedelta

random.seed(42)

HOSPITAIS = [
    "Hospital Vida Nova", "Hospital Santa Clara", "Hospital Boa Esperanca",
    "Hospital Sao Rafael Ficticio", "Hospital Central Unifor",
]

PROFISSIONAIS = [
    ("Dra. Camila Rocha", "medico"), ("Dr. Rafael Souza", "medico"),
    ("Enf. Patricia Lima", "enfermeiro"), ("Dr. Bruno Almeida", "medico"),
    ("Enf. Juliana Freitas", "enfermeiro"), ("Dra. Renata Costa", "medico"),
]

ESTADOS = ["UTI", "Semi-UTI", "Enfermaria", "Home Care"]

# ordem de "gravidade" pra saber o que e desescalonar/escalonar
ORDEM_ESTADO = {"UTI": 3, "Semi-UTI": 2, "Enfermaria": 1, "Home Care": 0}

CRITERIOS = [
    "estabilidade_hemodinamica",
    "sem_suporte_ventilatorio",
    "sem_drogas_vasoativas",
    "nivel_consciencia_preservado",
    "dor_controlada_via_oral",
    "aceitacao_dieta_oral",
    "mobilidade_compativel_proximo_nivel",
    "suporte_familiar_disponivel",
]
CRITERIOS_ALERTA = [
    "sinais_instabilidade_aguda",
    "necessidade_monitorizacao_continua",
]

JUSTIFICATIVAS = {
    "Desescalonar": [
        "Paciente estavel, sem necessidade de suporte intensivo. Indicado desescalonamento.",
        "Quadro em melhora consistente, criterios de seguranca atendidos.",
        "Boa evolucao clinica, apto para nivel de cuidado menos intensivo.",
    ],
    "Escalonar": [
        "Piora do quadro clinico, necessidade de monitorizacao intensiva.",
        "Instabilidade hemodinamica, indicado escalonamento de cuidado.",
        "Sinais de alerta identificados, requer suporte de nivel superior.",
    ],
    "Manter": [
        "Quadro estavel, sem indicacao de mudanca de nivel de cuidado no momento.",
        "Paciente em observacao, mantendo conduta atual.",
        "Aguardando resultado de exames antes de decidir por transicao.",
    ],
}

def gerar_criterios(direcao):
    criterios = {}
    if direcao == "Desescalonar":
        for c in CRITERIOS:
            criterios[c] = random.random() < 0.85
        for c in CRITERIOS_ALERTA:
            criterios[c] = random.random() < 0.05
    elif direcao == "Escalonar":
        for c in CRITERIOS:
            criterios[c] = random.random() < 0.25
        for c in CRITERIOS_ALERTA:
            criterios[c] = random.random() < 0.8
    else:  # Manter
        for c in CRITERIOS:
            criterios[c] = random.random() < 0.55
        for c in CRITERIOS_ALERTA:
            criterios[c] = random.random() < 0.3
    return criterios

def calcular_pontuacao(criterios):
    favoraveis = sum(1 for c in CRITERIOS if criterios[c])
    alerta = sum(1 for c in CRITERIOS_ALERTA if criterios[c])
    pontuacao = favoraveis - (alerta * 2)
    return max(0, min(10, pontuacao))

def proximo_estado(estado_atual, direcao):
    ordem = ORDEM_ESTADO[estado_atual]
    if direcao == "Manter":
        return estado_atual
    if direcao == "Desescalonar":
        novo_ordem = max(0, ordem - 1)
    else:  # Escalonar
        novo_ordem = min(3, ordem + 1)
    for estado, o in ORDEM_ESTADO.items():
        if o == novo_ordem:
            return estado
    return estado_atual

def gerar_internacao(id_internacao, id_paciente, hospital, data_inicio, n_avaliacoes):
    """Gera uma sequencia de avaliacoes (formularios) pra uma internacao,
    simulando evolucao real: comeca mais grave, tende a melhorar, com
    chance de piora no meio."""
    registros = []
    estado_atual = random.choices(["UTI", "Semi-UTI", "Enfermaria"], weights=[0.4, 0.3, 0.3])[0]
    data_atual = data_inicio

    for i in range(n_avaliacoes):
        prof_nome, prof_tipo = random.choice(PROFISSIONAIS)

        # probabilidade de cada direcao muda conforme o dia da internacao
        if i == 0:
            pesos = {"Manter": 0.6, "Desescalonar": 0.25, "Escalonar": 0.15}
        elif estado_atual == "Home Care":
            pesos = {"Manter": 1.0, "Desescalonar": 0.0, "Escalonar": 0.0}
        else:
            pesos = {"Manter": 0.35, "Desescalonar": 0.5, "Escalonar": 0.15}

        direcao = random.choices(list(pesos.keys()), weights=list(pesos.values()))[0]
        criterios = gerar_criterios(direcao)
        pontuacao = calcular_pontuacao(criterios)
        estado_recomendado = proximo_estado(estado_atual, direcao)

        registro = {
            "id_formulario": str(uuid.uuid4()),
            "id_internacao": id_internacao,
            "id_paciente": id_paciente,
            "id_profissional": str(uuid.uuid5(uuid.NAMESPACE_DNS, prof_nome)),
            "nome_profissional": prof_nome,
            "data_avaliacao": data_atual.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "hospital": hospital,
            "estado_atual": estado_atual,
            "estado_recomendado": estado_recomendado,
            "direcao_transicao": direcao,
            "criterios_avaliados": criterios,
            "pontuacao_seguranca": pontuacao,
            "justificativa": random.choice(JUSTIFICATIVAS[direcao]),
            "data_prevista_transicao": (data_atual + timedelta(days=1)).strftime("%Y-%m-%d") if direcao != "Manter" else None,
            "observacoes": "",
        }
        registros.append(registro)

        estado_atual = estado_recomendado
        data_atual = data_atual + timedelta(hours=random.randint(18, 30))

        if estado_atual == "Home Care":
            break

    return registros

def main():
    todos_registros = []
    data_base = datetime(2026, 6, 1)

    n_internacoes = 60
    for _ in range(n_internacoes):
        id_internacao = str(uuid.uuid4())
        id_paciente = str(uuid.uuid4())
        hospital = random.choice(HOSPITAIS)
        offset_dias = random.randint(0, 110)
        data_inicio = data_base + timedelta(days=offset_dias, hours=random.randint(0, 23))
        n_avaliacoes = random.randint(2, 7)
        registros = gerar_internacao(id_internacao, id_paciente, hospital, data_inicio, n_avaliacoes)
        todos_registros.extend(registros)

    print(f"total de formularios gerados: {len(todos_registros)}")
    print(f"total de internacoes: {n_internacoes}")

    # um arquivo JSON por formulario, como um file-arrival trigger real receberia
    import os
    out_dir = os.path.join(os.path.dirname(__file__), "formularios_json")
    os.makedirs(out_dir, exist_ok=True)
    for r in todos_registros:
        nome_arquivo = f"{r['data_avaliacao'][:10]}_{r['id_formulario']}.json"
        with open(os.path.join(out_dir, nome_arquivo), "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=2)

    # tambem salva um ndjson consolidado (mais facil de inspecionar/subir em lote)
    with open(os.path.join(os.path.dirname(__file__), "formularios_historico.ndjson"), "w", encoding="utf-8") as f:
        for r in todos_registros:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"arquivos individuais em: {out_dir}")
    print("consolidado em: formularios_historico.ndjson")

if __name__ == "__main__":
    main()
