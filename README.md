# Cluster Volumen Máximo — NQ Futures

Estrategia de trading para futuros NQ basada en el **cluster de volumen máximo**: el nivel de precio con mayor volumen acumulado en una ventana rolling (equivalente al POC dinámico que se ve en el perfil de volumen de NinjaTrader).

## Concepto

En NinjaTrader se puede visualizar el cluster de volumen de cada vela: la concentración de contratos negociados por nivel de precio. El nivel con más volumen (cluster máximo) actúa como imán para el precio.

**Lógica de la estrategia:**
1. Para cada vela, calcula el perfil de volumen de los últimos N minutos (ventana rolling)
2. Identifica el nivel de precio con más volumen acumulado → **cluster máximo (POC)**
3. Cuando el precio se aleja EXPAND_POINTS puntos del cluster máximo → señal de retorno
4. Filtro BID/ASK: confirma agotamiento del lado dominante antes de entrar

## Instalación

```bash
git clone https://github.com/mangelmartinezfer-hue/cluster-volumen-maximo.git
cd cluster-volumen-maximo
pip install pandas numpy
```

## Datos

Coloca los archivos de tick data en `data/historic/`:
```
data/historic/time_and_sales_nq_YYYYMMDD.csv
```

Formato del CSV (separador `;`, decimal `,`):
```
timestamp;precio;volumen;lado;bid;ask
2025-10-31 18:00:00.001;21000,25;12;ASK;21000,00;21000,25
```

## Uso

```bash
# Pipeline completo (un día)
python main_cluster.py

# O paso a paso:
python util_cluster.py    # Construye velas + cluster máximo rolling
python find_clusters.py   # Detecta señales de entrada
python strat_cluster.py   # Backtest y resultados
```

## Configuración principal (`config_cluster.py`)

| Parámetro | Valor por defecto | Descripción |
|-----------|------------------|-------------|
| `DATE` | `"20251031"` | Fecha a analizar |
| `CLUSTER_WINDOW_MINUTES` | `30` | Ventana rolling para construir el perfil de volumen |
| `MIN_CLUSTER_VOLUME` | `500` | Volumen mínimo en el cluster para activar señal |
| `EXPAND_POINTS` | `15.0` | Distancia del precio al cluster para entrar |
| `TP_POINTS` | `15.0` | Take profit |
| `SL_POINTS` | `9.0` | Stop loss |
| `FILTER_BY_BIDASK` | `True` | Filtro de flujo de órdenes |

## Archivos generados

| Archivo | Descripción |
|---------|-------------|
| `outputs/db_cluster_all_data_{DATE}.csv` | Velas con cluster POC calculado |
| `outputs/db_cluster_bins_{DATE}.csv` | Señales detectadas |
| `outputs/db_cluster_TR_{DATE}.csv` | Trades ejecutados con PnL |
| `outputs/db_cluster_signals_{DATE}.csv` | Auditoría de todas las señales |

## Diferencia con Trinchera

| | Trinchera | Cluster Volumen Máximo |
|--|-----------|------------------------|
| Trigger | Volumen total de la vela > umbral | Precio se aleja del POC rolling |
| Nivel de entrada | Close ± EXPAND_POINTS | POC ± EXPAND_POINTS |
| Referencia | Precio de cierre de la vela | Nivel de mayor liquidez acumulada |
| Ventana | 1 vela | Rolling N minutos |
