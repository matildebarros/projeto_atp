

import json
import os
import FreeSimpleGUI as sg

import graficos
from motor_simulacao import simular_sistema

CHAVES = ["lambda_rate", "num_maquinas", "service_distribution", "mean_service_time",
          "service_std_dev", "simulation_time", "drain_queue"]



def ler_numero(texto):
    texto = str(texto).replace(",", ".")
    if texto.replace(".", "", 1).isdigit():
        return float(texto)
    return -1



def ler_config(valores):
    config = {
        "lambda_rate": ler_numero(valores["lambda_rate"]),
        "num_maquinas": ler_numero(valores["num_maquinas"]),
        "service_distribution": valores["service_distribution"],
        "mean_service_time": ler_numero(valores["mean_service_time"]),
        "service_std_dev": ler_numero(valores["service_std_dev"]),
        "simulation_time": ler_numero(valores["simulation_time"]),
        "drain_queue": valores["drain_queue"]
    }
    if (config["lambda_rate"] <= 0 or config["num_maquinas"] <= 0 or config["mean_service_time"] <= 0 or config["service_std_dev"] < 0 or config["simulation_time"] <= 0 or config["num_maquinas"] != int(config["num_maquinas"])):
        return None
    config["num_maquinas"] = int(config["num_maquinas"])
    return config



def calcular_indicadores(resultados, config):
    total = 0
    concluidas = 0
    sem_espera = 0
    espera_max = 0
    soma_resposta = 0
    for amostra in resultados["historico_amostras"]:
        total = total + 1
        if amostra["espera"] == 0:
            sem_espera = sem_espera + 1
        if amostra["espera"] > espera_max:
            espera_max = amostra["espera"]
        if config["drain_queue"] or amostra["t_saida"] <= config["simulation_time"]:
            concluidas = concluidas + 1
            soma_resposta = soma_resposta + amostra["sistema"]

    fila_max = 0
    for instante, tamanho in resultados["serie_fila"]:
        if tamanho > fila_max:
            fila_max = tamanho

    kpis = resultados["kpis"]
    return {
        "Recebidas": total + resultados["fila_restante"],
        "Concluídas": concluidas,
        "Espera média": str(round(kpis["wq"], 1)) + " min",
        "Espera máxima": str(round(espera_max, 1)) + " min",
        "Sem espera": str(round(100 * sem_espera / max(total, 1), 1)) + "%",
        "Resposta média": str(round(soma_resposta / max(concluidas, 1), 1)) + " min",
        "Fila média": round(kpis["lq"], 2),
        "Fila máxima": fila_max,
        "Ocupação média": str(round(100 * kpis["rho"], 1)) + "%"
    }


def criar_cartao(nome):
    valor = sg.Text("-", key=nome, size=(9, 1), justification="center", font=("Verdana", 14, "bold"), text_color="white", background_color="#183440")
    return sg.Frame(nome, [[valor]], title_color="white", background_color="#183440")


def animar(resultados):
    ecra = sg.Graph(canvas_size=(700, 300), graph_bottom_left=(0, 0), graph_top_right=(700, 300), background_color="white", key="ecra")
    janela = sg.Window("Monitorização do laboratório", [[ecra]], finalize=True)

    tempo = 0
    stop = False
    while not stop and tempo <= resultados["tempo_final"]:
        evento, valores = janela.read(timeout=100)
        if evento == sg.WIN_CLOSED:
            stop = True
        else:
            fila = 0
            for instante, tamanho in resultados["serie_fila"]:
                if instante <= tempo:
                    fila = tamanho

            ecra.erase()
            ecra.draw_text("Tempo: " + str(tempo) + " min", (350, 260))
            ecra.draw_text("Amostras na fila: " + str(fila), (350, 240))
            for i in range(min(fila, 30)):
                ecra.draw_circle((60 + i * 20, 210), 8, fill_color="gold")


            x = 30
            y = 160
            for maquina in resultados["maquinas"]:
                cor = "green"
                for amostra in resultados["historico_amostras"]:
                    if (amostra["maquina"] == maquina["id"] and amostra["t_inicio"] <= tempo < amostra["t_saida"]):
                        cor = "red"

                ecra.draw_rectangle((x, y), (x + 90, y - 60), fill_color=cor)
                ecra.draw_text("MQ" + str(maquina["id"] + 1), (x + 45, y - 30), color="white")

                x = x + 110
                if x > 600:
                    x = 30
                    y = y - 70
            tempo = tempo + 1

    if not stop:
        janela.read()
    janela.close()




def iniciar_interface(caminho_perfil="perfil_padrao.json", seed_inicial=None):
    sg.theme("TealMono")
    resultados = None
    figuras = {}
    nomes = ["Recebidas", "Concluídas", "Espera média", "Espera máxima", "Sem espera", "Resposta média", "Fila média", "Fila máxima", "Ocupação média"]

    col_menu = [
        [sg.Text("Amostras por hora:", size=(22, 1)), sg.Input("20", key="lambda_rate", size=(8, 1))],
        [sg.Text("Número de máquinas:", size=(22, 1)), sg.Input("4", key="num_maquinas", size=(8, 1))],
        [sg.Text("Distribuição:", size=(22, 1)),
         sg.Combo(["normal", "exponential", "uniform"], default_value="normal", key="service_distribution", readonly=True, size=(11, 1))],
        [sg.Text("Duração média (min):", size=(22, 1)), sg.Input("8", key="mean_service_time", size=(8, 1))],
        [sg.Text("Desvio-padrão (min):", size=(22, 1)), sg.Input("2", key="service_std_dev", size=(8, 1))],
        [sg.Text("Tempo de simulação (min):", size=(22, 1)), sg.Input("480", key="simulation_time", size=(8, 1))],
        [sg.Checkbox("Processar a fila no fim", default=True, key="drain_queue")],
        [sg.HorizontalSeparator()],
        [sg.Button("Simular", key="-SIMULAR-", size=(18, 1), button_color=("#183440", "#2a9d8f"))],
        [sg.Button("Limpar", key="-LIMPAR-", size=(18, 1))],
        [sg.Button("Carregar perfil", key="-CARREGAR-", size=(18, 1))],
        [sg.Button("Gravar perfil", key="-GUARDAR-", size=(18, 1))],
        [sg.Button("Animação", key="-ANIMACAO-", size=(18, 1))],
        [sg.Button("Exportar gráficos", key="-EXPORTAR-", size=(18, 1))]
    ]

    linha1 = []
    linha2 = []
    for nome in nomes[:5]:
        linha1.append(criar_cartao(nome))
    for nome in nomes[5:]:
        linha2.append(criar_cartao(nome))

    separadores = [[
        sg.Tab("Fila", [[sg.Image(key="fila")]]),
        sg.Tab("Ocupação", [[sg.Image(key="ocupacao")]]),
        sg.Tab("Esperas", [[sg.Image(key="esperas")]]),
        sg.Tab("Gargalos", [[sg.Image(key="gargalos")]])
    ]]

    col_dados = [linha1, linha2, [sg.TabGroup(separadores, size=(800, 400))]]

    layout = [
        [sg.Text("Laboratório de Análises Clínicas 🔬", font=("Verdana", 18, "bold"))],
        [sg.HorizontalSeparator()],
        [sg.Column(col_menu, vertical_alignment="top"), sg.VerticalSeparator(), sg.Column(col_dados, vertical_alignment="top")]
    ]
    janela = sg.Window("Laboratório de Análises Clínicas", layout, finalize=True)

    def carregar_perfil(caminho):
        with open(caminho, encoding="utf-8") as ficheiro:
            perfil = json.load(ficheiro)
        for chave in CHAVES:
            if chave in perfil:
                janela[chave].update(perfil[chave])

    if os.path.exists(caminho_perfil):
        carregar_perfil(caminho_perfil)

    stop = False
    while not stop:
        evento, valores = janela.read()
        if evento == sg.WIN_CLOSED:
            stop = True

        elif evento == "-SIMULAR-":
            config = ler_config(valores)
            if config == None:
                sg.popup_ok("Valores inválidos.", title="Aviso")
            else:
                resultados = simular_sistema(config, seed=None)
                figuras["fila"] = graficos.grafico_fila(resultados)
                figuras["ocupacao"] = graficos.grafico_ocupacao(resultados)
                figuras["esperas"] = graficos.grafico_histograma(resultados)
                figuras["gargalos"] = graficos.grafico_gargalos(config)
                for chave in figuras:
                    figuras[chave].savefig(chave + ".png")
                    janela[chave].update(filename=chave + ".png", visible=True)
                indicadores = calcular_indicadores(resultados, config)
                for nome in nomes:
                    janela[nome].update(indicadores[nome])

        elif evento == "-LIMPAR-":
            resultados = None
            for nome in nomes:
                janela[nome].update("-")
            for chave in figuras:
                janela[chave].update(visible=False)
            figuras = {}

        elif evento == "-CARREGAR-":
            caminho = sg.popup_get_file("Escolha o perfil", file_types=(("JSON", "*.json"),))
            if caminho and os.path.exists(caminho):
                carregar_perfil(caminho)
                sg.popup_quick_message("Perfil carregado")

        elif evento == "-GUARDAR-":
            caminho = sg.popup_get_file("Guardar como", save_as=True, default_extension=".json", file_types=(("JSON", "*.json"),))
            config = ler_config(valores)
            if caminho and config != None:
                with open(caminho, "w", encoding="utf-8") as ficheiro:
                    json.dump(config, ficheiro, indent=2)
                sg.popup_quick_message("Perfil guardado.")
            elif caminho:
                sg.popup_ok("Valores inválidos.", title="Aviso")
        elif resultados is None:
            sg.popup_ok("Faça primeiro uma simulação.", title="Aviso")

        elif evento == "-ANIMACAO-":
            animar(resultados)
        

        elif evento == "-EXPORTAR-":
            pasta = sg.popup_get_folder("Escolha a pasta")
            if pasta:
                for chave in figuras:
                    figuras[chave].savefig(pasta + "/" + chave + ".png")
                sg.popup_ok("Gráficos exportados.")

    janela.close()