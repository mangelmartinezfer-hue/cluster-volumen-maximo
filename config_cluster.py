"""
Cluster Volumen Máximo — Configuración
"""

# ============================================================================
# DATOS
# ============================================================================
DATE = "20251031"  # Fecha del archivo time_and_sales_nq_{DATE}.csv

# ============================================================================
# CONSTRUCCIÓN DEL CLUSTER
# ============================================================================
BAR_SECONDS = 1                  # Duración de cada vela (segundos)
CLUSTER_WINDOW_MINUTES = 30      # Ventana rolling para acumular volumen por nivel
PRICE_TICK = 0.25                # Tamaño del tick NQ (resolución del perfil de volumen)
MIN_CLUSTER_VOLUME = 500         # Volumen mínimo en el cluster máximo para activar señal

# ============================================================================
# SEÑAL DE ENTRADA
# ============================================================================
# Entrada cuando el precio se aleja EXPAND_POINTS puntos del cluster máximo
EXPAND_POINTS = 15.0             # Distancia desde cluster máximo hasta nivel de entrada
ORDER_TIMEOUT_MINUTES = 0.15    # Tiempo máximo esperando que la orden se llene (~9 seg)

# ============================================================================
# GESTIÓN DE LA POSICIÓN
# ============================================================================
TP_POINTS = 15.0    # Take profit
SL_POINTS = 9.0     # Stop loss
SIGNAL_TIMEOUT_MINUTES = 10.0   # Tiempo máximo para que la operación llegue a TP/SL

# ============================================================================
# FILTRO BID/ASK (orden de flujo)
# ============================================================================
FILTER_BY_BIDASK = True
BIDASK_BUY_DOM_THRESHOLD  = 0.8   # ratio < 0.8 → compradores agresivos → solo SELL
BIDASK_SELL_DOM_THRESHOLD = 1.2   # ratio > 1.2 → vendedores agresivos  → solo BUY
BIDASK_SKIP_NEUTRAL = True        # Omitir si ratio está entre umbrales

# ============================================================================
# COSTES — NQ CME
# ============================================================================
NQ_CONTRACTS = 1
NQ_POINT_VALUE_USD = 20.0
NQ_TICK_SIZE_POINTS = 0.25
NQ_TICK_VALUE_USD = NQ_POINT_VALUE_USD * NQ_TICK_SIZE_POINTS

BROKER_COMMISSION_PER_CONTRACT_SIDE_USD = 0.85
EXCHANGE_AND_REGULATORY_FEES_PER_CONTRACT_SIDE_USD = 2.80
SLIPPAGE_TICKS_PER_SIDE = 1.0

COMMISSION_PER_TRADE_USD = (
    (BROKER_COMMISSION_PER_CONTRACT_SIDE_USD + EXCHANGE_AND_REGULATORY_FEES_PER_CONTRACT_SIDE_USD)
    * 2 * NQ_CONTRACTS
)
SLIPPAGE_POINTS = SLIPPAGE_TICKS_PER_SIDE * NQ_TICK_SIZE_POINTS
SLIPPAGE_USD_PER_TRADE = SLIPPAGE_POINTS * 2 * NQ_POINT_VALUE_USD * NQ_CONTRACTS
TOTAL_COST_USD_PER_TRADE = COMMISSION_PER_TRADE_USD + SLIPPAGE_USD_PER_TRADE

# ============================================================================
# REALISMO DEL BACKTEST
# ============================================================================
INTRABAR_POLICY = "SL_FIRST"      # Si TP y SL se tocan en la misma vela: SL_FIRST o TP_FIRST
AVOID_OVERLAPPING_TRADES = True    # Solo un trade activo a la vez
LIMIT_EXIT_TO_SIGNAL_TIMEOUT = True  # Forzar cierre al agotar SIGNAL_TIMEOUT_MINUTES
