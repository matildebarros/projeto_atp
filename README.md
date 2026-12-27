# projeto_atp

### Perfil Padrão (`perfil_padrao.json`)

Como o formato JSON não aceita comentários, estes campos ficam documentados aqui:

- **`lambda_rate`:** taxa média de chegada por hora (no motor é convertida para minutos com `lambda_rate / 60`).
- **`num_maquinas`:** número de servidores ou máquinas a trabalhar em paralelo.
- **`service_distribution`:** distribuição do tempo de serviço (`"normal"`, `"exponential"` ou `"uniform"`).
- **`mean_service_time`:** tempo médio de serviço (em minutos).
- **`service_std_dev`:** desvio padrão (usado quando a distribuição é `"normal"`).
- **`simulation_time`:** duração da simulação em minutos (`480` = turno de 8 horas).
- **`drain_queue`:** se `true`, no fim do tempo continua a escoar quem já entrou na fila; se `false`, corta no limite do tempo.

### Motor de simulação (`motor_simulacao.py`)

Este ficheiro é o «cérebro» do projeto: imita o funcionamento de uma fila com várias máquinas a trabalhar em paralelo ao longo do tempo.

O que faz, em termos simples:
- **Lê a configuração:** usa os parâmetros do `perfil_padrao.json` (ritmo de chegadas, número de máquinas, distribuição de atendimento, duração do turno e se deve esvaziar a fila no fim).
- **Mantém tudo reprodutível:** usa um gerador aleatório com `seed` para sortear chegadas e tempos de serviço sempre da mesma forma quando queremos comparar testes.
- **Gera tempos de atendimento:** suporta distribuições exponencial, uniforme e normal (evitando tempos negativos ou nulos).
- **Escolhe a máquina mais rápida:** usa um *min-heap* para saber em cada momento qual é a máquina que fica livre mais cedo.
- **Controla a fila e o fim do turno:** cada amostra tem um ID próprio, entra na fila se todas as máquinas estiverem ocupadas e, se `drain_queue` estiver ativo, continua a ser atendida após o fecho do horário.
- **Calcula os indicadores finais:** devolve o histórico de cada amostra, a evolução da fila ao longo do tempo e os KPIs principais (`volume`, espera média na fila `Wq`, tempo total `W`, fila média ponderada pelo tempo `Lq` e ocupação `rho`).

### Ponto de entrada (`main.py`)

Este ficheiro é a porta de arranque do projeto: liga a configuração e o motor de simulação sem misturar regras de cálculo nem desenho lá dentro.

O que faz, em termos simples:
- **Lê opções da linha de comandos:** aceita `--perfil` (JSON a usar), `--seed` (semente de reprodutibilidade) e `--cli` (execução apenas no terminal).
- **Valida o ficheiro de configuração:** confirma que o JSON existe e que a sintaxe é válida antes de avançar.
- **Executa o modo pedido:** em `--cli`, corre a simulação e imprime os KPIs (`volume`, `Wq`, `W`, `Lq` e `rho`); sem essa opção, serve de base para ligar a janela da interface gráfica (`interface_gui.py`).