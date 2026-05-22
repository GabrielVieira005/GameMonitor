# 🎮 Game Performance Monitor

Monitor de CPU, GPU, RAM, latência e packet loss durante sessões de gaming.

## Requisitos

- Python 3.8+
- As dependências (`psutil`, `GPUtil`) são instaladas automaticamente na primeira execução.

---

## Como usar

### 1. Iniciar o monitoramento

```bash
python game_monitor.py start
```

Com intervalo customizado (em segundos):

```bash
python game_monitor.py start --interval 2
```

### 2. Parar e salvar o CSV

```bash
python game_monitor.py stop
```

O arquivo CSV é salvo automaticamente em `./monitor_reports/`.

### 3. Verificar se está rodando

```bash
python game_monitor.py status
```

### 4. Ver resumo do último relatório

```bash
python game_monitor.py report
```

---

## Métricas coletadas

| Métrica | Descrição |
|---|---|
| CPU | Uso (%), frequência (MHz), núcleos |
| RAM | Usada (GB), total (GB), uso (%), swap |
| GPU | Uso (%), VRAM usada/total (MB), temperatura (°C) |
| Latência | Ping em ms (padrão: 8.8.8.8) |
| Packet Loss | % de pacotes perdidos |

---

## Adicionando novas métricas

1. Crie um método `collect_<nome>(self)` na classe `MetricsCollector` que retorna um `dict`
2. Adicione `"<nome>"` na lista `self.enabled_metrics`

Já existem métricas prontas para ativar — basta descomentar na lista:

```python
# "disk",         # uso do disco e I/O
# "temperature",  # sensores de temperatura (Linux/macOS)
# "battery",      # bateria (notebooks)
```

---

## Exemplo de saída no terminal

```
[2025-01-10 21:34:02]  CPU: 45.2%  RAM: 61.0%  GPU: 78.0%  Lat:  12.0ms  Loss:  0.0%
```

## Estrutura do CSV gerado

```
monitor_reports/
└── game_session_20250110_213400.csv
```

Colunas: `timestamp`, `cpu_usage_percent`, `cpu_freq_mhz`, `ram_used_gb`, `ram_usage_percent`, `gpu_usage_percent`, `gpu_temp_c`, `network_latency_ms`, `network_packet_loss_percent`, ...
