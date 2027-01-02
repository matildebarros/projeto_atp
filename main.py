from __future__ import annotations #ativa anotações de tipo modernas (evita problemas em versões mais antigas de python)

import argparse #módulo padrão para ler argumentos passados na linha de comandos (como cli, perfil e seed)
import json #permite validar/ler o ficheiro de configuração em formato JSON
from pathlib import Path #manipula caminhos de ficheiros de forma limpa e independente do sistema operativo

from motor_simulacao import carregar_perfil_e_simular #importa a função do motor que carrega o JSON e corre a simulação


def _parse_args() -> argparse.Namespace: #define uma função auxiliar privada que devolve os argumentos lidos
    parser = argparse.ArgumentParser(description="Arranque da simulação de eventos discretos.") #cria o analisador de argumentos com a descrição do programa
    parser.add_argument(
        "--perfil",
        default="perfil_padrao.json",
        help="Caminho para o ficheiro JSON de configuração.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Semente para reprodutibilidade.",
    )
    parser.add_argument(
        "--cli", #cria um boolenao True caso escrevermos --cli, caso contrário é False
        action="store_true",
        help="Executa apenas no terminal sem abrir a interface gráfica.",
    )
    return parser.parse_args() #lê e devolve os argumentos efetivamente passados no terminal


def main() -> None: #função principal de arranque 
    args = _parse_args()
    caminho_perfil = Path(args.perfil)

    if not caminho_perfil.exists(): #verifica se o ficheiro existe no disco
        raise FileNotFoundError(f"Perfil não encontrado: {caminho_perfil}")
    #interrompe com erro explícito se faltar o JSON
    try: #inicia um bloco de validação para apanhar JSON mal formatado
        json.loads(caminho_perfil.read_text(encoding="utf-8"))
        #lê o ficheiro em UTF-8 e tenta fazer parse do JSON.
        #parse= ler um texto ou ficheiro e convertê-lo numa estrutura que o programa consiga usar
    except json.JSONDecodeError as exc: #apanha o erro se houver sintaxe inválida 
        raise ValueError(f"JSON inválido em {caminho_perfil}: {exc}") from exc
    #relança como ValueError mantendo a causa original 
    if args.cli: #se tiver --cli, executa a simulação com o perfil e a seed escolhidos
        resultado = carregar_perfil_e_simular(str(caminho_perfil), seed=args.seed)
        kpis = resultado["kpis"] #extrai o dicionário de indicadores finais
        print(f"Concluídas: {kpis['volume']} | Fila restante: {resultado['fila_restante']}")
        print( #imprime os KPIs formatados
            f"Wq: {kpis['wq']:.2f} min | W: {kpis['w']:.2f} min | "
            f"Lq: {kpis['lq']:.2f} | rho: {kpis['rho']:.1%}"
        )
    else: #ramo alternativo caso não coloquemos --cli
        # Quando o interface_gui.py tiver a função de arranque pronta, liga-se aqui.
        resultado = carregar_perfil_e_simular(str(caminho_perfil), seed=args.seed)
        print(f"UI ainda não ligada; simulação base concluída ({resultado['kpis']['volume']} amostras).")

        
        from interface_gui import iniciar_interface

        iniciar_interface(str(caminho_perfil), seed_inicial=args.seed)
#corre a simulação base de contingência enquanto a GUI não está ligada
#avisa no terminal que ainda não há janela aberta

if __name__ == "__main__": #garante o código seguinte só corre quando executamos main.py diretamente (e não se for importado noutro ficheiro)
    main() #chama a função principal 