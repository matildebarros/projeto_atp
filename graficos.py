
import matplotlib
matplotlib.use("Agg")  # os gráficos não abrem janelas próprias
import matplotlib.pyplot as plt

from motor_simulacao import simular_sistema


def grafico_fila(resultados):
    tempos = []
    tamanhos = []
    for tempo, tamanho in resultados["serie_fila"]:
        tempos.append(tempo)
        tamanhos.append(tamanho)

    figura = plt.figure(figsize=(8, 4))
    plt.step(tempos, tamanhos, where="post", color = "#1f6f8b")
    plt.fill_between(tempos,tamanhos, step='post', color = "#69b3cd", alpha = 0.7)
    plt.title("Evolução da fila de espera")
    plt.xlabel("Tempo (min)")
    plt.ylabel("Amostras em espera")
    plt.grid(alpha = 0.5)
    plt.tight_layout()
    plt.close()
    return figura


def grafico_ocupacao(resultados):
    nomes = []
    taxas = []
    for maquina in resultados["maquinas"]:
        nomes.append("MQ" + str(maquina["id"] + 1))   
        taxas.append(maquina["ocupacao"] * 100)

    figura = plt.figure(figsize=(8, 4))
    plt.bar(nomes, taxas, color = "#2a9d8f", edgecolor = "#177166", linewidth = 1.5)
    plt.title("Taxa de ocupação dos analisadores")
    plt.xlabel("Analisador")
    plt.ylabel("Ocupação (%)")
    plt.ylim(0, 100)
    plt.grid(alpha=0.5, axis = 'y')
    plt.tight_layout()
    plt.close()
    return figura


def grafico_histograma(resultados):
    esperas = []
    for amostra in resultados["historico_amostras"]:
        esperas.append(amostra["espera"])

    figura = plt.figure(figsize=(8, 4))
    plt.hist(esperas, bins=20, edgecolor = "#225778", color = "#457b9d")
    plt.title("Tempos de espera na fila")
    plt.xlabel("Espera (min)")
    plt.ylabel("Número de amostras")
    plt.grid(alpha=0.5, axis = 'y')
    plt.tight_layout()
    plt.close()
    return figura


def grafico_gargalos(config, repeticoes=10):
    taxas = []
    medias = []
    for taxa in range(10, 61, 5):
        config_teste = config.copy()
        config_teste["lambda_rate"] = taxa

        soma = 0
        for k in range(repeticoes):
            resultados = simular_sistema(config_teste, seed=None)
            soma = soma + resultados["kpis"]["wq"]

        taxas.append(taxa)
        medias.append(soma / repeticoes)

    figura = plt.figure(figsize=(8, 4))
    plt.plot(taxas, medias, marker="o", color = '#e76f51')
    plt.title("Estudo de gargalos")
    plt.xlabel("Taxa de chegada (amostras/hora)")
    plt.ylabel("Espera média (min)")
    plt.grid(alpha = 0.5)
    plt.tight_layout()
    plt.close()
    return figura