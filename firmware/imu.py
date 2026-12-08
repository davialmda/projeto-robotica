import csv
import socket
import math
import codecs
import matplotlib.pyplot as plt

from collections import deque
from datetime import datetime
from matplotlib.animation import FuncAnimation

# configurações do esp

#ip e porta usados para conectar ao esp (consultar o código do esp no repositório para eventuais dúvidas)
ESP_IP = "192.168.4.1" 
ESP_PORT = 5000

CSV_COLUMNS = [
    "t_ms",
    "ax_g",
    "ay_g",
    "az_g",
    "wx_rads",
    "wy_rads",
    "wz_rads",
    "acc_mag_g",
    "y_filt_g",
    "passo",
]

# Intervalo de atualização dos gráficos
UPDATE_INTERVAL_MS = 50

# Tempo exibido na janela do gráfico
WINDOW_SECONDS = 30

# Quantidade máxima de amostras mantidas na memória
MAX_PLOT_POINTS = 6000


# criação dos gráficos

def criar_graficos():

    fig, axes = plt.subplots(
        4,
        1,
        figsize=(15, 13),
        sharex=True
    )

    fig.suptitle(
        "Monitoramento em Tempo Real - Andador ESP32",
        fontsize=16,
        fontweight="bold"
    )

    #aceleração

    lines = {}

    lines["ax_g"], = axes[0].plot(
        [], [],
        label="Aceleração X",
        linewidth=1
    )

    lines["ay_g"], = axes[0].plot(
        [], [],
        label="Aceleração Y",
        linewidth=1
    )

    lines["az_g"], = axes[0].plot(
        [], [],
        label="Aceleração Z",
        linewidth=1
    )

    axes[0].set_title("Aceleração nos três eixos")
    axes[0].set_ylabel("Aceleração (g)")
    axes[0].legend(loc="upper right")
    axes[0].grid(True, alpha=0.3)

    # velocidade angular

    lines["wx_rads"], = axes[1].plot(
        [], [],
        label="Velocidade angular X",
        linewidth=1
    )

    lines["wy_rads"], = axes[1].plot(
        [], [],
        label="Velocidade angular Y",
        linewidth=1
    )

    lines["wz_rads"], = axes[1].plot(
        [], [],
        label="Velocidade angular Z",
        linewidth=1
    )

    axes[1].set_title("Velocidade angular - Giroscópio")
    axes[1].set_ylabel("Velocidade (rad/s)")
    axes[1].legend(loc="upper right")
    axes[1].grid(True, alpha=0.3)

    # Maginitude da aceleração e sinal filtrado 

    lines["acc_mag_g"], = axes[2].plot(
        [], [],
        label="Magnitude da aceleração",
        linewidth=1
    )

    lines["y_filt_g"], = axes[2].plot(
        [], [],
        label="Sinal filtrado",
        linewidth=1.2
    )

    axes[2].set_title(
        "Magnitude da aceleração e sinal filtrado"
    )

    axes[2].set_ylabel("Aceleração (g)")
    axes[2].legend(loc="upper right")
    axes[2].grid(True, alpha=0.3)

    # detecção de passos

    lines["passo"], = axes[3].step(
        [],
        [],
        where="post",
        label="Detecção de passos",
        linewidth=1.5
    )

    axes[3].set_title("Contagem ou estado de detecção de passos")
    axes[3].set_ylabel("Passos")
    axes[3].set_xlabel("Tempo (segundos)")
    axes[3].legend(loc="upper right")
    axes[3].grid(True, alpha=0.3)

    # finalização

    plt.tight_layout(
        rect=[0, 0, 1, 0.97]
    )

    return fig, axes, lines

# função main

def main():

    timestamp_str = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    output_file = f"dados_andador_{timestamp_str}.csv"

    graph_file = f"graficos_andador_{timestamp_str}.png"

    rows_saved = 0

    sock = None
    csv_file = None
    fig = None
    animation = None

    print("=" * 60)
    print("MONITORAMENTO EM TEMPO REAL - ESP32")
    print("=" * 60)

    print(
        f"\nConectando ao ESP32 em {ESP_IP}:{ESP_PORT}..."
    )

    try:

        #conexão tcp com o esp

        sock = socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM
        )

        sock.settimeout(10.0)

        sock.connect(
            (ESP_IP, ESP_PORT)
        )

        # Socket não bloqueante para permitir atualização
        # contínua da interface gráfica.

        sock.setblocking(False)

        print("\n[OK] ESP32 conectado!")

        #criação do arquivo csv

        csv_file = open(
            output_file,
            mode="w",
            newline="",
            encoding="utf-8"
        )

        writer = csv.writer(csv_file)

        writer.writerow(CSV_COLUMNS)

        print(f"[OK] Arquivo CSV: {output_file}")

        print("\nIniciando monitoramento em tempo real...")
        print("Feche a janela dos gráficos ou pressione Ctrl+C para encerrar.\n")

        # armazenamento das amostras

        dados = {
            col: deque(maxlen=MAX_PLOT_POINTS)
            for col in CSV_COLUMNS
        }

        # Decodificador incremental para receber dados UTF-8
        # mesmo quando um caractere chega dividido entre pacotes.

        decoder = codecs.getincrementaldecoder("utf-8")(
            errors="replace"
        )

        buffer = ""

        connected = True

        #criação da interface gráfica 

        fig, axes, lines = criar_graficos()

        # processamento de cada linha recebida

        def processar_linha(line):

            nonlocal rows_saved

            line = line.strip()

            if not line:
                return

            # Mensagens informativas enviadas pelo ESP32

            if line.startswith("#"):

                print(line)

                return

            parts = [
                p.strip()
                for p in line.split(",")
            ]

            # Verifica a quantidade de colunas

            if len(parts) != len(CSV_COLUMNS):

                print(
                    f"\n[AVISO] Quantidade incorreta de colunas: {line}"
                )

                return

            try:

                # Converte e valida todos os valores numéricos

                valores = [
                    float(p)
                    for p in parts
                ]

                if not all(
                    math.isfinite(v)
                    for v in valores
                ):

                    raise ValueError("Valor não finito")

            except ValueError:

                print(
                    f"\nLinha inválida: {line}"
                )

                return
            
            #salvamento no csv
      
      

            writer.writerow(parts)

            rows_saved += 1

            # armazenamento para os gráficos

            for col, valor in zip(
                CSV_COLUMNS,
                valores
            ):

                dados[col].append(valor)

            #atualização do arquivo

            if rows_saved % 250 == 0:

                csv_file.flush()

                print(
                    f"[OK] Amostras recebidas: {rows_saved}",
                    end="\r"
                )

        # função de atyakuzação em tempo real

        def atualizar_graficos(frame):

            nonlocal buffer
            nonlocal connected

            # recebimento dos dados do ESP32

            if connected:

                try:

                    while True:

                        try:

                            chunk = sock.recv(8192)

                        except BlockingIOError:

                            # Não existem mais dados disponíveis
                            # neste instante.

                            break

                        if not chunk:

                            # ESP32 encerrou a conexão.

                            buffer += decoder.decode(
                                b"",
                                final=True
                            )

                            connected = False

                            break

                        buffer += decoder.decode(chunk)

                except OSError as e:

                    print(
                        f"\n[ERRO] Falha na comunicação: {e}"
                    )

                    connected = False

                # separação das linhas recebidas    

                while "\n" in buffer:

                    line, buffer = buffer.split(
                        "\n",
                        1
                    )

                    processar_linha(
                        line.rstrip("\r")
                    )

                # Processa eventual última linha sem \n

                if not connected and buffer.strip():

                    processar_linha(
                        buffer.rstrip("\r")
                    )

                    buffer = ""

            # atualização dos gráficos

            if dados["t_ms"]:

                # Converte milissegundos para segundos

                tempo = [
                    t / 1000.0
                    for t in dados["t_ms"]
                ]

                # Atualiza todas as curvas

                for col, linha in lines.items():

                    linha.set_data(
                        tempo,
                        list(dados[col])
                    )

                # janela temporal móvel 

                tempo_final = tempo[-1]

                tempo_inicial = max(
                    tempo[0],
                    tempo_final - WINDOW_SECONDS
                )

                if tempo_final <= tempo_inicial:

                    tempo_final = tempo_inicial + 1.0

                axes[-1].set_xlim(
                    tempo_inicial,
                    tempo_final
                )

                # ajuste automático eixo y

                for ax in axes:

                    ax.relim()

                    ax.autoscale_view(
                        scalex=False,
                        scaley=True
                    )

            # encerramento conexão 
            if not connected:

                csv_file.flush()

                print(
                    "\n\n[AVISO] Conexão encerrada pelo ESP32."
                )

                plt.close(fig)

            return tuple(lines.values())

        # animação do gráfico em tempo real

        animation = FuncAnimation(
            fig,
            atualizar_graficos,
            interval=UPDATE_INTERVAL_MS,
            blit=False,
            cache_frame_data=False
        )

        # Mantém a interface gráfica ativa

        plt.show()

    except KeyboardInterrupt:

        print(
            "\n\nColeta interrompida pelo usuário."
        )

    except socket.timeout:

        print(
            "\nTempo esgotado aguardando conexão/dados do ESP32."
        )

    except OSError as e:

        print(
            f"\nProblema de comunicação: {e}"
        )

    except Exception as e:

        print(
            f"\n Erro durante a execução: {e}"
        )

    finally:

        # finalização do arquivo csv

        if csv_file is not None:

            csv_file.flush()

            csv_file.close()

        # salvando os gráficos

        if fig is not None and rows_saved > 0:

            try:

                fig.savefig(
                    graph_file,
                    dpi=200,
                    bbox_inches="tight"
                )

                print(
                    f"\n[OK] Gráficos salvos em: {graph_file}"
                )

            except Exception as e:

                print(
                    f"\n[ERRO] Não foi possível salvar os gráficos: {e}"
                )

        #encerramento socket

        if sock is not None:

            sock.close()

        # resumo coleta

        print("\n" + "=" * 60)

        print("COLETA FINALIZADA")

        print("=" * 60)

        print(
            f"Total de amostras recebidas: {rows_saved}"
        )

        if rows_saved > 0:

            print(
                f"Arquivo CSV: {output_file}"
            )

            print(
                f"Imagem dos gráficos: {graph_file}"
            )

        else:

            print(
                "Nenhuma amostra válida foi recebida."
            )

# chamando a função main

if __name__ == "__main__":

    main()
