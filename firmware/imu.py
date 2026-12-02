import csv
import socket
import sys
import time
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


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"dados_andador_{ts}.csv"
    rows_saved = 0

    print(f"Arquivo: {output_file}")
    print("Pressione Ctrl+C para encerrar.\n")

    try:
        with open(output_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(CSV_COLUMNS)
            f.flush()

            while True:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(5.0)

                try:
                    print(f"Conectando em {ESP_IP}:{ESP_PORT}...")
                    sock.connect((ESP_IP, ESP_PORT))
                    print("Conectado! Recebendo amostras...")

                    buffer = ""
                    while True:
                        data = sock.recv(4096)
                        if not data:
                            print("\nConexao encerrada. Reconectando...")
                            break

                        buffer += data.decode("utf-8", errors="replace")
                        while "\n" in buffer:
                            line, buffer = buffer.split("\n", 1)
                            line = line.strip()
                            if not line:
                                continue

                            if line.startswith("#"):
                                print(f"\n{line}")
                                continue

                            parts = [p.strip() for p in line.split(",")]
                            if len(parts) == len(CSV_COLUMNS):
                                writer.writerow(parts)
                                rows_saved += 1
                                if rows_saved % 50 == 0:
                                    f.flush()
                                    print(f"[OK] {rows_saved} amostras", end="\r")

                except socket.timeout:
                    print("\nTempo esgotado. Reconectando em 2s...")
                except OSError as e:
                    print(f"\nErro de rede: {e}. Reconectando em 2s...")
                finally:
                    sock.close()

                time.sleep(2.0)

    except KeyboardInterrupt:
        print(f"\n\nEncerrado. Total salvo: {rows_saved} amostras.")
        print(f"Arquivo: {output_file}")
        sys.exit(0)


if __name__ == "__main__":
    main()


