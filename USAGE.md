# 🎮 Game Monitor - Sunshine/Moonlight

Monitor de performance para streaming de jogos via Sunshine/Moonlight com coleta de métricas em tempo real.

## Instalação

```bash
pip install psutil gputil
```

## Uso

### 1️⃣ No Servidor (HOST - Sunshine)

Primeiro, obtenha o IP do cliente:

```powershell
python game_monitor.py start --mode host --remote 192.168.1.100
```

**Substitua `192.168.1.100` pelo IP da sua máquina cliente.**

### 2️⃣ Na Máquina Cliente (CLIENT - Moonlight)

Obtenha o IP do servidor:

```powershell
python game_monitor.py start --mode client --remote 192.168.1.50
```

**Substitua `192.168.1.50` pelo IP do seu servidor Sunshine.**

### 3️⃣ Parar o Monitoramento

```powershell
python game_monitor.py stop
```

Isto salva um arquivo CSV com todos os dados coletados.

### 4️⃣ Ver Relatório

```powershell
python game_monitor.py report
```

Mostra resumo do último arquivo CSV gerado.

### 5️⃣ Verificar Status

```powershell
python game_monitor.py status
```

## Métricas Coletadas

**Locais (em ambos os modos):**
- ✓ CPU (uso %, frequência MHz, núcleos)
- ✓ RAM (uso GB, percentual)
- ✓ GPU (uso %, memória, temperatura)
- ⏳ FPS (pendente - integração com RTSS/Afterburner)

**De Rede:**
- ✓ Latência (ms) para a máquina remota
- ✓ Perda de pacotes (%)

## Arquivos Gerados

Os CSVs são salvos em: `./monitor_reports/`

Nomes: `game_session_YYYYMMDD_HHMMSS.csv`

## Exemplo de Fluxo Completo

```powershell
# Terminal 1: No servidor
python game_monitor.py start --mode host --remote 192.168.1.100

# Terminal 2: Na máquina cliente (após conectar ao Sunshine)
python game_monitor.py start --mode client --remote 192.168.1.50

# Jogar por alguns minutos...

# Parar ambos (em seus terminais respectivos)
python game_monitor.py stop

# Ver resultados
python game_monitor.py report
```

## Dicas

- **Intervalo**: Use `--interval 2` para coletar a cada 2 segundos (padrão: 1s)
- **IPs Locais**: No Windows, use `ipconfig` para descobrir seu IP
- **GPU NVIDIA**: Instale CUDA Toolkit para leituras mais precisas
- **FPS**: Para medir FPS, considere usar RTSS (RivaTuner Statistics Server) junto

## Solução de Problemas

### "Nenhum monitor rodando"
- Certifique-se de estar no diretório correto
- Verifique o comando anterior com `python game_monitor.py status`

### "Latência mostra timeout"
- Verifique se o IP remoto está correto
- Certifique-se que a rede entre as máquinas está acessível (ping)
- Tente: `ping 192.168.1.100`

### "GPU não aparece"
- GPU NVIDIA: Instale GPUtil (`pip install gputil`)
- GPU AMD: Atualmente não suportado (considere implementar com ROCm)

---

**Desenvolvido para Sunshine/Moonlight Streaming** 🎮
