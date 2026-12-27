# motor de simulacao de eventos discretos e calculo de metricas

from __future__ import annotations # permite usar anotações de tipo modernas sem problemas de avaliação em tempo de execução

import heapq # fornece a estrutura de min_heap para descobrir rapidamente qual máquina liberta mais cedo
import json 
import math 
from pathlib import Path
from typing import Any # para as funções serem mais genéricas

import numpy as np # gera números aleatórios


def _gerar_tempo_servico( # recebe o gerador aleatório rng, o nome da distribuição, a media e o desvio padrao
    rng: np.random.Generator, #sorteia os tempos entre chegadas e os tempos de serviço
    distribuicao: str,
    media: float,
    desvio_padrao: float = 0.0,
) -> float: #mais direto, para saber logo que o resultado esta em decimais
    dist = distribuicao.strip().lower() #normaliza distribuicao para aceitar variações de maiusculas/espaços
    if dist == "exponential": #sorteia 3 casos (exponencial, uniform e normal)
        valor = float(rng.exponential(scale=media))
    elif dist == "uniform":
        # Intervalo simétrico em torno da média (mínimo positivo)
        amplitude = media * 0.5
        baixo = max(0.01, media - amplitude)
        alto = max(baixo + 0.01, media + amplitude)
        valor = float(rng.uniform(low=baixo, high=alto))
    elif dist == "normal":
        # Normal truncada para evitar tempos nulos ou negativos
        #loc= localização
        #scale= desvio padrão
        valor = float(rng.normal(loc=media, scale=max(0.0, desvio_padrao)))
        if valor <= 0.0:
            valor = max(0.01, media * 0.1)
    else: #ValueError se receber uma distribuição desconhecida 
        raise ValueError(f"Distribuição não suportada: {distribuicao}")
    return max(0.01, valor)


def _calcular_lq_ponderado(serie_fila: list[tuple[float, int]], tempo_fim: float) -> float:
    if len(serie_fila) < 2 or tempo_fim <= serie_fila[0][0]:
        return 0.0
#calcula a média da fila ponderada pelo tempo (área sob a curva da série (tempo, tamaho da fila) dividida pela duração total)
    area = 0.0 #se houver menos de 2 pontos ou duração inválida, devolve 0.0
    t_anterior, q_anterior = serie_fila[0]
    for t_atual, q_atual in serie_fila[1:]:
        if t_atual > t_anterior:
            area += q_anterior * (t_atual - t_anterior)
        t_anterior, q_anterior = t_atual, q_atual

    if tempo_fim > t_anterior:
        area += q_anterior * (tempo_fim - t_anterior)
#soma à área q_anterior * (tempo_fim - t_anterior) em cada intervalo, estende o último estado até ao tempo_fim e divide por duracao_total
    duracao_total = tempo_fim - serie_fila[0][0]
    return area / duracao_total if duracao_total > 0 else 0.0

#seed= número inicial que alimento o gerador de números aleatórios (rng)
def simular_sistema(config: dict[str, Any], seed: int | None = 42) -> dict[str, Any]:
    lambda_hora = float(config["lambda_rate"])
    num_maquinas = int(config["num_maquinas"])
    distribuicao = str(config.get("service_distribution", "normal"))
    media_servico = float(config["mean_service_time"])
    desvio_servico = float(config.get("service_std_dev", 0.0))
    tempo_simulacao = float(config["simulation_time"])
    drain_queue = bool(config.get("drain_queue", True))
    # extrai lambda_rate, num_maquinas, service_distribution, mean_service_time, service_std_dev, simulation_time e drain_queue; valida que máquinas e taxa são > 0.

    if num_maquinas <= 0:
        raise ValueError("num_maquinas tem de ser maior que 0.")
    if lambda_hora <= 0:
        raise ValueError("lambda_rate tem de ser maior que 0.")
#cria o gerador com seed, converte lambda para minutos (lambda_hora/60), cria o heap de máquinas livres em 0.0, zera acumuladores de trabalho, prepara fila_espera, historico_minutos e serie_fila.
    rng = np.random.default_rng(seed)
    lambda_min = lambda_hora / 60.0

    # Min-heap de tempos de libertação de cada máquina: (t_livre, id_maquina)
    heap_maquinas: list[tuple[float, int]] = [(0.0, i) for i in range(num_maquinas)]
    heapq.heapify(heap_maquinas)

    tempo_trabalho_maquinas = [0.0] * num_maquinas
    fila_espera: list[tuple[int, float]] = []  # (amostra_id, t_chegada)
    historico_amostras: list[dict[str, float | int]] = []
    serie_fila: list[tuple[float, int]] = [(0.0, 0)]

    t_atual = 0.0
    amostra_id = 0

    def registar_fila(tempo: float) -> None: # regista o tamanho da fila apenas quando muda (ou atualiza no mesmo instante), evitando duplicados desnecessários
        tamanho = len(fila_espera)
        if serie_fila[-1][0] == tempo:
            serie_fila[-1] = (tempo, tamanho)
        elif serie_fila[-1][1] != tamanho:
            serie_fila.append((tempo, tamanho))

    def atender_amostra(amostra_id_atual: int, t_chegada_amostra: float, t_referencia: float) -> None:
        t_livre, maq_id = heapq.heappop(heap_maquinas)
        duracao = _gerar_tempo_servico(rng, distribuicao, media_servico, desvio_servico)
        t_inicio = max(t_chegada_amostra, t_livre, t_referencia)
        t_saida = t_inicio + duracao
        tempo_trabalho_maquinas[maq_id] += duracao
        heapq.heappush(heap_maquinas, (t_saida, maq_id))
        historico_amostras.append(
            {
                "id": amostra_id_atual,
                "maquina": maq_id,
                "t_chegada": t_chegada_amostra,
                "t_inicio": t_inicio,
                "t_saida": t_saida,
                "espera": t_inicio - t_chegada_amostra,
                "sistema": t_saida - t_chegada_amostra,
            }
        )

    # 1. Fase de chegadas até tempo_simulacao
    t_chegada = t_atual + float(rng.exponential(scale=1.0 / lambda_min))
    while t_chegada <= tempo_simulacao:
        t_atual = t_chegada
        amostra_id += 1
        id_chegada = amostra_id

        # Libertar máquinas que já terminaram antes de t_chegada
        #antes de processar a nova chegada, liberta da fila as amostras cujas máquinas já terminaral ((heap_maquinas[0][0] <= t_chegada), atualiza o heap e regista o histórico.
        while fila_espera and heap_maquinas[0][0] <= t_chegada:
            id_fila, t_chegada_fila = fila_espera.pop(0)
            t_livre_antes = heap_maquinas[0][0]
            atender_amostra(id_fila, t_chegada_fila, t_livre_antes)
            registar_fila(t_livre_antes)

        # Verificar se há máquina livre para a nova chegada
        #se houver máquina livre e ninguém à espera, inicia o serviço de imediato, caso contrário, coloca t_chegada em fila_espera e regista na série.
        if heap_maquinas[0][0] <= t_chegada and not fila_espera:
            atender_amostra(id_chegada, t_chegada, t_chegada)
        else:
            fila_espera.append((id_chegada, t_chegada))
            registar_fila(t_chegada)

        t_chegada = t_atual + float(rng.exponential(scale=1.0 / lambda_min))

    # 2. Drenagem opcional da fila no fim do turno
    # se drain_queue for True, continua a retirar amostras de fila_espera e a atribuí-las às máquinas até a fila ficar vazia.
    if drain_queue:
        while fila_espera:
            id_fila, t_chegada_fila = fila_espera.pop(0)
            t_livre_antes = heap_maquinas[0][0]
            atender_amostra(id_fila, t_chegada_fila, t_livre_antes)
            registar_fila(max(t_livre_antes, t_chegada_fila))

    #define tempo_final (com ou sem extensão pela drenagem) e fecha a série da fila.
    max_saida = max([h["t_saida"] for h in historico_amostras], default=tempo_simulacao)
    tempo_final = max(tempo_simulacao, float(max_saida)) if drain_queue else tempo_simulacao
    registar_fila(tempo_final)
#calcula volume, Wq (média de espera), W (média de sistema), Lq (via calcular_lq_ponderado), ocupação por máquina (tempo_trabalho / tempo_final, limitada a 1.0) e ocupação global rho.
    n_concluidas = len(historico_amostras)
    wq = sum(h["espera"] for h in historico_amostras) / n_concluidas if n_concluidas else 0.0
    w = sum(h["sistema"] for h in historico_amostras) / n_concluidas if n_concluidas else 0.0
    lq = _calcular_lq_ponderado(serie_fila, tempo_final)

    ocupacao_maquinas = [
        min(1.0, tempo_trab / tempo_final) if tempo_final > 0 else 0.0
        for tempo_trab in tempo_trabalho_maquinas
    ]
    ocupacao_global = sum(ocupacao_maquinas) / num_maquinas
    
    return {
        "maquinas": [
            {
                "id": i,
                "tempo_trabalho": tempo_trabalho_maquinas[i],
                "ocupacao": ocupacao_maquinas[i],
            }
            for i in range(num_maquinas)
        ],
        #devolve o dicionário completo com maquinas, historico_amostras, serie_fila, tempo_fila, amostras_concluidas, fila_restante e kpis.
        "historico_amostras": historico_amostras,
        "serie_fila": serie_fila,
        "tempo_final": tempo_final,
        "amostras_concluidas": n_concluidas,
        "fila_restante": len(fila_espera),
        "kpis": {
            "volume": n_concluidas,
            "wq": wq,
            "w": w,
            "lq": lq,
            "rho": ocupacao_global,
        },
    }

#carregar_perfil_e_simular lê perfil_padrao_json em UTF-8 e chama simular_sistema
def carregar_perfil_e_simular(caminho_json: str = "perfil_padrao.json", seed: int | None = 42) -> dict[str, Any]:
    dados = json.loads(Path(caminho_json).read_text(encoding="utf-8"))
    return simular_sistema(dados, seed=seed)

#o bloco __main__ corre o teste rápido no terminal e imprime os KPIs resumidos
if __name__ == "__main__":
    resultado = carregar_perfil_e_simular("perfil_padrao.json")
    kpis = resultado["kpis"]
    print(f"Concluídas: {kpis['volume']} | Fila restante: {resultado['fila_restante']}")
    print(f"Wq: {kpis['wq']:.2f} min | W: {kpis['w']:.2f} min | Lq: {kpis['lq']:.2f} | rho: {kpis['rho']:.1%}")
    if math.isnan(kpis["wq"]):
        print("Aviso: Wq deu NaN.")