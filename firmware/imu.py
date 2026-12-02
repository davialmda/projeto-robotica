import csv
import socket
import os
import math
import matplotlib.pyplot as plt
from datetime import datetime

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


def gerar_graficos(csv_file, png_file):
    """Carrega o CSV e gera gráficos de séries temporais."""

    dados = {col: [] for col in CSV_COLUMNS}

    with open(csv_file, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        for row in reader:
            try:
                for col in CSV_COLUMNS:
                    valor = float(row[col])
                    dados[col].append(valor)
            except (ValueError, KeyError, TypeError):
                continue

    if not dados["t_ms"]:
        print("[AVISO] Nenhuma amostra válida para gerar gráficos.")
        return

    # Converte milissegundos para segundos
    tempo = [t / 1000.0 for t in dados["t_ms"]]

    fig, axes = plt.subplots(
        4, 1,
        figsize=(15, 13),
        sharex=True
    )

    fig.suptitle(
        "Análise Temporal dos Dados do Andador - ESP32",
        fontsize=16,
        fontweight="bold"
    )

    # --------------------------------------------------
    # 1. ACELERAÇÃO
    # --------------------------------------------------

    axes[0].plot(
        tempo, dados["ax_g"],
        label="Aceleração X",
        linewidth=1
    )

    axes[0].plot(
        tempo, dados["ay_g"],
        label="Aceleração Y",
        linewidth=1
    )

    axes[0].plot(
        tempo, dados["az_g"],
        label="Aceleração Z",
        linewidth=1
    )

    axes[0].set_title("Aceleração nos três eixos")
    axes[0].set_ylabel("Aceleração (g)")
    axes[0].legend(loc="upper right")
    axes[0].grid(True, alpha=0.3)

    # --------------------------------------------------
    # 2. VELOCIDADE ANGULAR
    # --------------------------------------------------

    axes[1].plot(
        tempo, dados["wx_rads"],
        label="Velocidade angular X",
        linewidth=1
    )

    axes[1].plot(
        tempo, dados["wy_rads"],
        label="Velocidade angular Y",
        linewidth=1
    )

    axes[1].plot(
        tempo, dados["wz_rads"],
        label="Velocidade angular Z",
        linewidth=1
    )

    axes[1].set_title("Velocidade angular - Giroscópio")
    axes[1].set_ylabel("Velocidade (rad/s)")
    axes[1].legend(loc="upper right")
    axes[1].grid(True, alpha=0.3)

    # --------------------------------------------------
    # 3. MAGNITUDE E SINAL FILTRADO
    # --------------------------------------------------

    axes[2].plot(
        tempo, dados["acc_mag_g"],
        label="Magnitude da aceleração",
        linewidth=1
    )

    axes[2].plot(
        tempo, dados["y_filt_g"],
        label="Sinal filtrado",
        linewidth=1.2
    )

    axes[2].set_title("Magnitude da aceleração e sinal filtrado")
    axes[2].set_ylabel("Aceleração (g)")
    axes[2].legend(loc="upper right")
    axes[2].grid(True, alpha=0.3)

    # --------------------------------------------------
    # 4. DETECÇÃO DE PASSOS
    # --------------------------------------------------

    axes[3].step(
        tempo,
        dados["passo"],
        where="post",
        label="Detecção de passos",
        linewidth=1.5
    )

    axes[3].set_title("Contagem ou estado de detecção de passos")
    axes[3].set_ylabel("Passos")
    axes[3].set_xlabel("Tempo (segundos)")
    axes[3].legend(loc="upper right")
    axes[3].grid(True, alpha=0.3)

    # --------------------------------------------------
    # FINALIZAÇÃO
    # --------------------------------------------------

    plt.tight_layout(rect=[0, 0, 1, 0.97])

    fig.savefig(
        png_file,
        dpi=200,
        bbox_inches="tight"
    )

    print(f"\n[OK] Gráficos salvos em: {png_file}")

    plt.show()
    plt.close(fig)


def main():

    timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")

    output_file = f"dados_andador_{timestamp_str}.csv"
    graph_file = f"graficos_andador_{timestamp_str}.png"

    rows_saved = 0

    print(f"Conectando ao ESP32 em {ESP_IP}:{ESP_PORT}...")

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:

            sock.settimeout(10.0)
            sock.connect((ESP_IP, ESP_PORT))

            print(f"Conectado! Salvando amostras em: {output_file}")
            print("Pressione Ctrl+C para encerrar.\n")

            with open(
                output_file,
                mode="w",
                newline="",
                encoding="utf-8"
            ) as f:

                writer = csv.writer(f)
                writer.writerow(CSV_COLUMNS)

                buffer = ""

                while True:

                    data = sock.recv(4096)

                    if not data:
                        print("\nConexão encerrada pelo ESP32.")
                        break

                    buffer += data.decode(
                        "utf-8",
                        errors="replace"
                    )

                    while "\n" in buffer:

                        line, buffer = buffer.split("\n", 1)
                        line = line.strip()

                        if not line:
                            continue

                        if line.startswith("#"):
                            print(line)
                            continue

                        parts = [p.strip() for p in line.split(",")]

                        if len(parts) == len(CSV_COLUMNS):

                            try:
                                # Valida os dados numéricos
                                [float(p) for p in parts]

                                writer.writerow(parts)
                                rows_saved += 1

                            except ValueError:
                                print(f"\n[AVISO] Linha inválida: {line}")
                                continue

                            if rows_saved % 250 == 0:

                                f.flush()

                                print(
                                    f"[OK] {rows_saved} amostras salvas...",
                                    end="\r"
                                )

    except KeyboardInterrupt:

        print("\n\nColeta interrompida pelo usuário.")

    except socket.timeout:

        print(
            "\nTempo esgotado aguardando dados do ESP32. "
            "Verifique a conexão Wi-Fi."
        )

    except OSError as e:

        print(f"\nErro de rede: {e}")

    finally:

        print(f"\nTotal de amostras recebidas: {rows_saved}")

    # Gera os gráficos automaticamente após a coleta
    if os.path.exists(output_file) and rows_saved > 0:

        print("\nGerando gráficos de séries temporais...")

        gerar_graficos(output_file, graph_file)

    else:

        print("[AVISO] Não existem dados suficientes para gerar gráficos.")


if __name__ == "__main__":
    main()
