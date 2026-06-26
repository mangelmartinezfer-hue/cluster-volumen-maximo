"""
Cluster Volumen Máximo — Backtest de la estrategia
Lee los eventos de find_clusters.py y simula las operaciones tick a tick.
Exporta db_cluster_TR_{DATE}.csv con el resultado de cada trade.
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime

from config_cluster import (
    DATE, TP_POINTS, SL_POINTS, ORDER_TIMEOUT_MINUTES, SIGNAL_TIMEOUT_MINUTES,
    NQ_CONTRACTS, NQ_POINT_VALUE_USD, NQ_TICK_SIZE_POINTS,
    COMMISSION_PER_TRADE_USD, SLIPPAGE_POINTS, SLIPPAGE_USD_PER_TRADE,
    TOTAL_COST_USD_PER_TRADE, INTRABAR_POLICY,
    AVOID_OVERLAPPING_TRADES, LIMIT_EXIT_TO_SIGNAL_TIMEOUT,
)

CURRENT_DIR  = Path(__file__).resolve().parent
OUTPUTS_DIR  = CURRENT_DIR / "outputs"
BINS_FILE    = OUTPUTS_DIR / f"db_cluster_bins_{DATE}.csv"
ALL_DATA     = OUTPUTS_DIR / f"db_cluster_all_data_{DATE}.csv"
OUTPUT_FILE  = OUTPUTS_DIR / f"db_cluster_TR_{DATE}.csv"
SIGNALS_FILE = OUTPUTS_DIR / f"db_cluster_signals_{DATE}.csv"

for f in [BINS_FILE, ALL_DATA]:
    if not f.exists():
        raise FileNotFoundError(f"No encontrado: {f}")

POINT_VALUE = NQ_POINT_VALUE_USD * NQ_CONTRACTS

print("=" * 80)
print("CLUSTER VOLUMEN MÁXIMO — BACKTEST")
print("=" * 80)
print(f"  TP: {TP_POINTS} pts  SL: {SL_POINTS} pts")
print(f"  Coste total por trade: ${TOTAL_COST_USD_PER_TRADE:.2f}")
print(f"  Política intrabar: {INTRABAR_POLICY}")

# ── Cargar datos ──────────────────────────────────────────────────────────────
bins = pd.read_csv(BINS_FILE, sep=";", decimal=",", low_memory=False)
bars = pd.read_csv(ALL_DATA,  sep=";", decimal=",", low_memory=False)
bins["timestamp"] = pd.to_datetime(bins["timestamp"])
bars["timestamp"] = pd.to_datetime(bars["timestamp"])

for col in ["end_order_timeout", "end_signal_timeout", "start_timestamp"]:
    bins[col] = pd.to_datetime(bins[col])

print(f"[OK] {len(bins):,} señales  |  {len(bars):,} velas")

# ── Backtest ──────────────────────────────────────────────────────────────────
trades   = []
signals  = []
in_trade = False

for _, sig in bins.iterrows():
    direction   = sig["direction"]          # "BUY" o "SELL"
    entry_price = sig["close"]              # precio al que entra la orden límite
    order_end   = sig["end_order_timeout"]
    signal_end  = sig["end_signal_timeout"]
    sig_ts      = sig["timestamp"]

    # Ajuste de slippage en la entrada
    if direction == "BUY":
        fill_price = entry_price + SLIPPAGE_POINTS
        tp_price   = fill_price + TP_POINTS
        sl_price   = fill_price - SL_POINTS
    else:
        fill_price = entry_price - SLIPPAGE_POINTS
        tp_price   = fill_price - TP_POINTS
        sl_price   = fill_price + SL_POINTS

    # Registro de señal
    signals.append({
        "signal_ts":      sig_ts,
        "direction":      direction,
        "entry_price":    entry_price,
        "cluster_poc":    sig["cluster_poc_price"],
        "cluster_vol":    sig["cluster_poc_volume"],
        "dist_to_cluster": sig["dist_to_cluster"],
        "bid_ask_ratio":  sig["bid_ask_ratio"],
    })

    if AVOID_OVERLAPPING_TRADES and in_trade:
        continue

    # Velas posteriores a la señal (ventana de tiempo)
    future = bars[
        (bars["timestamp"] > sig_ts) &
        (bars["timestamp"] <= signal_end)
    ]

    # Fase 1: esperar a que la orden se llene (precio llega al nivel de entrada)
    filled = False
    fill_bar_ts = None
    for _, bar in future[future["timestamp"] <= order_end].iterrows():
        if direction == "BUY"  and bar["low"]  <= entry_price:
            filled = True; fill_bar_ts = bar["timestamp"]; break
        if direction == "SELL" and bar["high"] >= entry_price:
            filled = True; fill_bar_ts = bar["timestamp"]; break

    if not filled:
        continue

    in_trade = True

    # Fase 2: gestionar la posición hasta TP/SL/timeout
    exit_price  = None
    exit_reason = None

    for _, bar in future[future["timestamp"] >= fill_bar_ts].iterrows():
        hits_tp = (direction == "BUY"  and bar["high"] >= tp_price) or \
                  (direction == "SELL" and bar["low"]  <= tp_price)
        hits_sl = (direction == "BUY"  and bar["low"]  <= sl_price) or \
                  (direction == "SELL" and bar["high"] >= sl_price)

        if hits_tp and hits_sl:
            if INTRABAR_POLICY == "SL_FIRST":
                exit_price = sl_price; exit_reason = "stop"
            else:
                exit_price = tp_price; exit_reason = "profit"
            break
        elif hits_tp:
            exit_price = tp_price; exit_reason = "profit"; break
        elif hits_sl:
            exit_price = sl_price; exit_reason = "stop";  break

        if LIMIT_EXIT_TO_SIGNAL_TIMEOUT and bar["timestamp"] >= signal_end:
            exit_price = bar["close"]; exit_reason = "timeout"; break

    if exit_price is None:
        exit_price = future.iloc[-1]["close"]; exit_reason = "timeout"

    in_trade = False

    # PnL
    if direction == "BUY":
        raw_pnl_pts = exit_price - fill_price
    else:
        raw_pnl_pts = fill_price - exit_price

    gross_usd = raw_pnl_pts * POINT_VALUE
    net_usd   = gross_usd - TOTAL_COST_USD_PER_TRADE

    trades.append({
        "signal_ts":       sig_ts,
        "direction":       direction,
        "entry_price":     entry_price,
        "fill_price":      fill_price,
        "exit_price":      exit_price,
        "exit_reason":     exit_reason,
        "tp_price":        tp_price,
        "sl_price":        sl_price,
        "cluster_poc":     sig["cluster_poc_price"],
        "cluster_vol":     sig["cluster_poc_volume"],
        "dist_to_cluster": sig["dist_to_cluster"],
        "bid_ask_ratio":   sig["bid_ask_ratio"],
        "pnl_points":      raw_pnl_pts,
        "gross_usd":       gross_usd,
        "cost_usd":        TOTAL_COST_USD_PER_TRADE,
        "net_usd":         net_usd,
        "win":             1 if exit_reason == "profit" else 0,
    })

# ── Guardar ──────────────────────────────────────────────────────────────────
df_trades  = pd.DataFrame(trades)
df_signals = pd.DataFrame(signals)
df_trades.to_csv(OUTPUT_FILE,  index=False, sep=";", decimal=",")
df_signals.to_csv(SIGNALS_FILE, index=False, sep=";", decimal=",")

# ── Resumen ───────────────────────────────────────────────────────────────────
print("\n" + "=" * 80)
print("RESULTADO DEL BACKTEST")
print("=" * 80)

if df_trades.empty:
    print("[WARN] Sin trades ejecutados.")
else:
    n      = len(df_trades)
    wins   = df_trades["win"].sum()
    wr     = wins / n * 100
    gross  = df_trades["gross_usd"].sum()
    costs  = df_trades["cost_usd"].sum()
    net    = df_trades["net_usd"].sum()
    net_p  = df_trades["pnl_points"].sum()
    by_dir = df_trades.groupby("direction")["pnl_points"].sum()
    by_ex  = df_trades["exit_reason"].value_counts()

    print(f"  Trades       : {n}")
    print(f"  Win rate     : {wr:.1f}%  ({wins}W / {n-wins}L)")
    print(f"  PnL bruto    : {df_trades['pnl_points'].sum():+.2f} pts  (${gross:+,.0f})")
    print(f"  Costes       : ${costs:,.0f}")
    print(f"  PnL neto     : {net_p:+.2f} pts  (${net:+,.0f})")
    print(f"  Salidas por TP      : {by_ex.get('profit', 0)}")
    print(f"  Salidas por SL      : {by_ex.get('stop', 0)}")
    print(f"  Salidas por timeout : {by_ex.get('timeout', 0)}")
    print(f"  BUY  PnL     : {by_dir.get('BUY',  0):+.2f} pts")
    print(f"  SELL PnL     : {by_dir.get('SELL', 0):+.2f} pts")

print(f"\n[OK] Trades guardados: {OUTPUT_FILE.name}")
print("[SUCCESS] Backtest completado")
print("=" * 80)
