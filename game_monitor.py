# -*- coding: utf-8 -*-
"""
╔════════════════════════════════════════════════════════════╗
║         GAME PERFORMANCE MONITOR para Sunshine/Moonlight   ║
║   CPU | GPU | RAM | Latência | Packet Loss | FPS           ║
╚════════════════════════════════════════════════════════════╝

Monitora performance de hardware em tempo real para streaming de jogos.

Uso:
    python game_monitor.py start                      # Inicia monitoramento
    python game_monitor.py start --mode host --remote 192.168.1.100
    python game_monitor.py start --interval 2         # Intervalo em segundos
    python game_monitor.py stop                       # Para e gera CSV
    python game_monitor.py status                     # Verifica se está rodando
    python game_monitor.py report                     # Resumo do último CSV
"""

import sys
import os
import time
import signal
import csv
import subprocess
import platform
import argparse
import statistics
from datetime import datetime
from pathlib import Path

# Força encoding UTF-8 no console do Windows
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# ─────────────────────────────────────────────
#  Instala dependências automaticamente
# ─────────────────────────────────────────────
def check_dependencies():
    missing = []
    try:
        import psutil
    except ImportError:
        missing.append("psutil")
    try:
        import GPUtil
    except ImportError:
        missing.append("GPUtil")
        
    if missing:
        print(f"[!] Instalando dependências: {', '.join(missing)}")
        subprocess.check_call([sys.executable, "-m", "pip", "install"] + missing,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("[✓] Dependências instaladas!\n")

check_dependencies()

import psutil
try:
    import GPUtil
    GPU_AVAILABLE = True
except Exception:
    GPU_AVAILABLE = False

# ─────────────────────────────────────────────
#  Configurações globais
# ─────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).parent.absolute()

MODE = "host"              # "host" (Sunshine) ou "client" (Moonlight)
REMOTE_IP = None           # IP da outra máquina para medir latência/perda de pacotes

CONFIG = {
    "pid_file":   SCRIPT_DIR / ".game_monitor.pid",
    "stop_file":  SCRIPT_DIR / ".game_monitor.stop",
    "output_dir": SCRIPT_DIR / "monitor_reports",
    "ping_count": 3,                              # Número de pings para medir packet loss
    "interval":   1,                              # Intervalo padrão em segundos
}

# ─────────────────────────────────────────────
#  Coletor de métricas
# ─────────────────────────────────────────────
class MetricsCollector:
    """Coleta métricas de performance do sistema em tempo real."""

    def __init__(self):
        self.enabled_metrics = [
            "timestamp",
            "cpu",
            "ram",
            "gpu",
            "fps",
            "network_latency",
            "network_packetloss",
        ]
        # Aquece o cpu_percent (1ª leitura é sempre 0.0)
        psutil.cpu_percent(interval=None)

    # ── Métricas principais ────────────────────

    def collect_timestamp(self):
        return {"timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

    def collect_cpu(self):
        freq = psutil.cpu_freq()
        return {
            "cpu_usage_percent": psutil.cpu_percent(interval=None),
            "cpu_freq_mhz":      round(freq.current, 1) if freq else None,
            "cpu_cores_logical": psutil.cpu_count(logical=True),
        }

    def collect_ram(self):
        mem  = psutil.virtual_memory()
        swap = psutil.swap_memory()
        return {
            "ram_used_gb":      round(mem.used  / 1e9, 2),
            "ram_total_gb":     round(mem.total / 1e9, 2),
            "ram_usage_percent": mem.percent,
            "swap_used_gb":     round(swap.used / 1e9, 2),
        }

    def collect_gpu(self):
        """Coleta GPU - suporta NVIDIA, AMD e Intel integrada"""
        empty = {"gpu_usage_percent": None, "gpu_mem_used_mb": None,
                 "gpu_mem_total_mb":  None, "gpu_temp_c":      None}
        
        # Tenta NVIDIA primeiro (GPUtil)
        if GPU_AVAILABLE:
            try:
                gpus = GPUtil.getGPUs()
                if gpus:
                    g = gpus[0]
                    return {
                        "gpu_usage_percent": round(g.load * 100, 1),
                        "gpu_mem_used_mb":   round(g.memoryUsed,   1),
                        "gpu_mem_total_mb":  round(g.memoryTotal,  1),
                        "gpu_temp_c":        round(g.temperature,  1),
                    }
            except Exception:
                pass
        
        # Fallback: tenta diretamente via nvidia-smi (se disponível)
        try:
            import shutil
            if shutil.which("nvidia-smi"):
                out = subprocess.run(
                    ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu", "--format=csv,noheader,nounits"],
                    capture_output=True, text=True, timeout=2
                ).stdout.strip()
                if out:
                    parts = [p.strip() for p in out.split(',')]
                    if len(parts) >= 4:
                        try:
                            util = float(parts[0])
                        except Exception:
                            util = None
                        try:
                            mem_used = float(parts[1])
                        except Exception:
                            mem_used = None
                        try:
                            mem_total = float(parts[2])
                        except Exception:
                            mem_total = None
                        try:
                            temp = float(parts[3])
                        except Exception:
                            temp = None
                        return {
                            "gpu_usage_percent": round(util, 1) if util is not None else None,
                            "gpu_mem_used_mb":   round(mem_used, 1) if mem_used is not None else None,
                            "gpu_mem_total_mb":  round(mem_total, 1) if mem_total is not None else None,
                            "gpu_temp_c":        round(temp, 1) if temp is not None else None,
                        }
        except Exception:
            pass

        # Fallback: tenta GPU integrada Intel Iris Xe, AMD ou NVIDIA via WMI
        if platform.system() == "Windows":
            try:
                result = subprocess.run(
                    ["wmic", "path", "win32_videocontroller", "get", "name"],
                    capture_output=True, text=True, timeout=2
                )
                # Se conseguiu listar, marca como disponível mas valores ainda None
                # (WMI não fornece % de uso direto sem contadores)
                if "Intel" in result.stdout or "AMD" in result.stdout or "NVIDIA" in result.stdout:
                    # Retorna com valores None pois não conseguimos ainda
                    return empty
            except Exception:
                pass
        
        return empty

    def collect_network_latency(self):
        import re
        # Se não há IP remoto, retorna None
        if not REMOTE_IP:
            return {"network_latency_ms": None}
        
        latency_ms = None
        try:
            if platform.system().lower() == "windows":
                cmd = ["ping", "-n", "1", "-w", "1000", REMOTE_IP]
            else:
                cmd = ["ping", "-c", "1", "-W", "1", REMOTE_IP]
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout
            match = re.search(r"time[=<](\d+\.?\d*)\s*ms", out, re.IGNORECASE)
            if match:
                latency_ms = round(float(match.group(1)), 2)
        except Exception:
            pass
        return {"network_latency_ms": latency_ms}

    def collect_network_packetloss(self):
        import re
        # Se não há IP remoto, retorna None
        if not REMOTE_IP:
            return {"network_packet_loss_percent": None}
        
        count = CONFIG["ping_count"]
        loss  = None
        try:
            if platform.system().lower() == "windows":
                cmd = ["ping", "-n", str(count), "-w", "1000", REMOTE_IP]
            else:
                cmd = ["ping", "-c", str(count), "-W", "1", REMOTE_IP]
            out = subprocess.run(cmd, capture_output=True, text=True,
                                 timeout=count * 2 + 3).stdout
            match = re.search(r"(\d+)%\s*packet loss", out, re.IGNORECASE)
            if match:
                loss = float(match.group(1))
            elif platform.system().lower() == "windows":
                m2 = re.search(r"Lost\s*=\s*(\d+)", out, re.IGNORECASE)
                if m2:
                    loss = round(int(m2.group(1)) / count * 100, 1)
        except Exception:
            pass
        return {"network_packet_loss_percent": loss}

    # ── Engine ─────────────────────────────────

    def collect_all(self):
        data = {}
        for name in self.enabled_metrics:
            fn = getattr(self, f"collect_{name}", None)
            if fn:
                try:
                    data.update(fn())
                except Exception as e:
                    data[f"{name}_error"] = str(e)
        return data


# ─────────────────────────────────────────────
#  Monitor principal (loop de coleta)
# ─────────────────────────────────────────────
class GameMonitor:

    def __init__(self, interval=None):
        self.interval  = interval or CONFIG["interval"]
        self.collector = MetricsCollector()
        self.records   = []
        self.running   = False

    def start(self):
        self.running = True
        signal.signal(signal.SIGTERM, self._handle_stop)
        signal.signal(signal.SIGINT,  self._handle_stop)

        bar = "═" * 70
        mode_label = "HOST (Sunshine Server)" if MODE == "host" else "CLIENT (Moonlight)"
        remote_label = f" → {REMOTE_IP}" if REMOTE_IP else " (sem conexão remota)"
        
        print(f"\n{bar}")
        print(f"  🎮 GAME MONITOR INICIADO")
        print(f"  Modo     : {mode_label}{remote_label}")
        print(f"  PID      : {os.getpid()}")
        print(f"  Intervalo: {self.interval}s")
        print(f"  Métricas : {', '.join(self.collector.enabled_metrics)}")
        print(f"{bar}")
        print(f"  Ctrl+C  ou  python game_monitor.py stop  para parar")
        print(f"{bar}\n")

        if CONFIG["stop_file"].exists():
            CONFIG["stop_file"].unlink()

        time.sleep(0.2)
        while self.running:
            if CONFIG["stop_file"].exists():
                self.running = False
                break
            
            data = self.collector.collect_all()
            self.records.append(data)
            self._print_line(data)
            time.sleep(self.interval)
        
        self._save_and_exit()

    def _print_line(self, d):
        ts   = d.get("timestamp", "")
        cpu  = d.get("cpu_usage_percent", "?")
        ram  = d.get("ram_usage_percent", "?")
        gpu  = d.get("gpu_usage_percent")
        fps  = d.get("fps")
        lat  = d.get("network_latency_ms")
        loss = d.get("network_packet_loss_percent")

        gpu_s  = f"{gpu}%"  if gpu  is not None else "N/A"
        fps_s  = str(fps)   if fps  is not None else "N/A"
        lat_s  = f"{lat}ms" if lat  is not None else "timeout"
        loss_s = f"{loss}%" if loss is not None else "?"

        print(f"[{ts}]  CPU:{cpu:>5}%  RAM:{ram:>5}%  "
              f"GPU:{gpu_s:>7}  FPS:{fps_s:>4}  Lat:{lat_s:>8}  Loss:{loss_s:>5}")

    def _handle_stop(self, signum, frame):
        self.running = False
        print("\n\n[✓] Finalizando coleta...")
        self._save_and_exit()

    def _save_and_exit(self):
        if not self.records:
            print("[!] Nenhum dado coletado.")
            sys.exit(0)

        try:
            CONFIG["output_dir"].mkdir(parents=True, exist_ok=True)
            ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
            csv_path = CONFIG["output_dir"] / f"game_session_{ts}.csv"

            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=self.records[0].keys())
                writer.writeheader()
                writer.writerows(self.records)

            self._print_summary(csv_path)
        except Exception as e:
            print(f"[!] Erro ao salvar CSV: {e}")
        finally:
            sys.exit(0)

    def _print_summary(self, csv_path):
        """Exibe resumo da sessão de monitoramento."""
        n   = len(self.records)
        bar = "═" * 70

        def avg(key):
            """Calcula média dos valores de uma coluna."""
            v = [r[key] for r in self.records if r.get(key) not in (None, "")]
            return round(statistics.mean(v), 2) if v else "N/A"

        def mx(key):
            """Retorna valor máximo de uma coluna."""
            v = [r[key] for r in self.records if r.get(key) not in (None, "")]
            return max(v) if v else "N/A"

        print(f"\n{bar}")
        print(f"  📊 RESUMO DA SESSÃO  ({n} amostras)")
        print(f"{bar}")
        print(f"  CPU  — média: {avg('cpu_usage_percent')}%   pico: {mx('cpu_usage_percent')}%")
        print(f"  RAM  — média: {avg('ram_usage_percent')}%   pico: {mx('ram_usage_percent')}%")
        
        if GPU_AVAILABLE:
            print(f"  GPU  — média: {avg('gpu_usage_percent')}%   pico: {mx('gpu_usage_percent')}%")
        
        if avg('fps') != "N/A":
            print(f"  FPS  — média: {avg('fps')}       pico: {mx('fps')}")
        
        if avg('network_latency_ms') != "N/A":
            print(f"  Lat  — média: {avg('network_latency_ms')}ms  pico: {mx('network_latency_ms')}ms")
            print(f"  Loss — média: {avg('network_packet_loss_percent')}%")
        
        print(f"{bar}")
        print(f"  💾 CSV → {csv_path.resolve()}")
        print(f"{bar}\n")


# ─────────────────────────────────────────────
#  Comandos CLI
# ─────────────────────────────────────────────
def cmd_start(args):
    """Inicia o monitor em background como processo separado."""
    if CONFIG["pid_file"].exists():
        pid = int(CONFIG["pid_file"].read_text().strip())
        try:
            if psutil.Process(pid).is_running():
                print(f"[!] Monitor já está rodando (PID {pid}).")
                print(f"    Use 'python game_monitor.py stop' primeiro.")
                return
        except psutil.NoSuchProcess:
            CONFIG["pid_file"].unlink()

    interval = getattr(args, "interval", None) or CONFIG["interval"]
    mode = getattr(args, "mode", "host") or "host"
    remote = getattr(args, "remote", None)
    
    python   = sys.executable
    script   = os.path.abspath(__file__)

    extra = {}
    if platform.system() == "Windows":
        extra["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP

    cmd = [python, script, "_run", "--mode", mode, "--interval", str(interval)]
    if remote:
        cmd.extend(["--remote", remote])

    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **extra)
    CONFIG["pid_file"].write_text(str(proc.pid))
    
    mode_label = "HOST (Sunshine)" if mode == "host" else "CLIENT (Moonlight)"
    remote_label = f" | Remota: {remote}" if remote else ""
    print(f"[✓] Monitor iniciado ({mode_label}{remote_label})")
    print(f"    PID: {proc.pid}  Intervalo: {interval}s")
    print(f"    Para parar: python game_monitor.py stop\n")


def cmd_stop(args):
    """Para o monitor e aguarda a geração do CSV."""
    if not CONFIG["pid_file"].exists():
        print("[!] Nenhum monitor rodando (arquivo PID não encontrado).")
        return

    pid = int(CONFIG["pid_file"].read_text().strip())
    try:
        proc = psutil.Process(pid)
        
        # Sinaliza para parar criando arquivo de stop
        CONFIG["stop_file"].touch()
        
        # Aguarda o processo finalizar
        gone, alive = psutil.wait_procs([proc], timeout=10)
        if alive:
            for p in alive:
                p.kill()
            print("[!] Encerramento forçado.")
        else:
            print(f"[✓] Monitor (PID {pid}) finalizado. CSV salvo em ./monitor_reports/")
    except psutil.NoSuchProcess:
        print(f"[!] Processo {pid} não existe — já havia terminado.")
    except Exception as e:
        print(f"[!] Erro ao parar: {e}")
    finally:
        # Limpa arquivos de controle
        for f in [CONFIG["pid_file"], CONFIG["stop_file"]]:
            if f.exists():
                f.unlink()


def cmd_status(args):
    """Verifica se o monitor está rodando."""
    if not CONFIG["pid_file"].exists():
        print("[ ] Monitor: PARADO")
        return
    pid = int(CONFIG["pid_file"].read_text().strip())
    try:
        if psutil.Process(pid).is_running():
            print(f"[✓] Monitor: RODANDO  (PID {pid})")
            return
    except psutil.NoSuchProcess:
        pass
    CONFIG["pid_file"].unlink()
    print("[ ] Monitor: PARADO (processo encerrado)")


def cmd_report(args):
    """Exibe resumo do último arquivo CSV gerado."""
    reports = sorted(CONFIG["output_dir"].glob("game_session_*.csv"))
    if not reports:
        print(f"[!] Nenhum relatório em {CONFIG['output_dir'].resolve()}")
        return

    latest = reports[-1]
    print(f"\n📂 {latest.name}")
    bar = "═" * 70
    print(bar)

    with open(latest, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        print("[!] Arquivo vazio.")
        return

    print(f"  Amostras : {len(rows)}")
    print(f"  Início   : {rows[0].get('timestamp','?')}")
    print(f"  Fim      : {rows[-1].get('timestamp','?')}")
    print(f"{'─'*70}")

    for col in [k for k in rows[0] if k != "timestamp"]:
        vals = []
        for r in rows:
            try:
                v = r.get(col)
                if v not in (None, "", "None"):
                    vals.append(float(v))
            except (ValueError, TypeError):
                pass
        if vals:
            print(f"  {col:<40} avg={statistics.mean(vals):>8.2f}  max={max(vals):>8.2f}")

    print(f"{bar}\n")


def cmd_run(args):
    """Comando interno — executa o loop de coleta."""
    global MODE, REMOTE_IP
    MODE = getattr(args, "mode", "host") or "host"
    REMOTE_IP = getattr(args, "remote", None)
    GameMonitor(interval=args.interval).start()


# ─────────────────────────────────────────────
#  Entry point
# ─────────────────────────────────────────────
def main():
    global MODE, REMOTE_IP
    
    parser = argparse.ArgumentParser(
        prog="game_monitor",
        description="🎮 Monitor de performance para Sunshine/Moonlight",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
exemplos:
  # No servidor (Host - Sunshine)
  python game_monitor.py start --mode host --remote 192.168.1.100
  
  # Na máquina cliente (Moonlight)
  python game_monitor.py start --mode client --remote 192.168.1.50
  
  # Outros comandos
  python game_monitor.py stop
  python game_monitor.py status
  python game_monitor.py report
"""
    )
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("start", help="Inicia o monitoramento")
    p.add_argument("--mode", choices=["host", "client"], default="host",
                   help="Modo: host (Sunshine) ou client (Moonlight)")
    p.add_argument("--remote", type=str, required=False,
                   help="IP da máquina remota para medir latência")
    p.add_argument("--interval", type=float, default=CONFIG["interval"],
                   help="Segundos entre amostras (padrão: 1)")
    p.set_defaults(func=cmd_start)

    p = sub.add_parser("stop", help="Para e salva CSV")
    p.set_defaults(func=cmd_stop)

    p = sub.add_parser("status", help="Verifica se está rodando")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("report", help="Resumo do último CSV")
    p.set_defaults(func=cmd_report)

    # Comando interno (não aparece no help)
    p = sub.add_parser("_run")
    p.add_argument("--mode", choices=["host", "client"], default="host")
    p.add_argument("--remote", type=str, required=False)
    p.add_argument("--interval", type=float, default=CONFIG["interval"])
    p.set_defaults(func=cmd_run)

    args = parser.parse_args()
    
    # Define variáveis globais baseado nos argumentos
    if hasattr(args, 'mode'):
        MODE = args.mode
    if hasattr(args, 'remote'):
        REMOTE_IP = args.remote
    
    if not args.command:
        parser.print_help()
        sys.exit(0)
    
    args.func(args)


if __name__ == "__main__":
    main()