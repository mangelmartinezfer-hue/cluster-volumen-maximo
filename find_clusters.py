"""
Cluster Volumen Máximo — Detección de señales
Detecta velas donde el precio se aleja EXPAND_POINTS del cluster máximo
y el volumen del cluster supera MIN_CLUSTER_VOLUME.
Exporta db_cluster_bins_{DATE}.csv con los eventos de entrada.
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import timedelta

from config_cluster import (
    DATE, EXPAND_POINTS, MIN_CLUSTER_VOLUME, ORDER_TIMEOUT_MINUTES,
    SIGNAL_TIMEOUT_MINUTES, FILTER_BY_BIDASK,
    BIDASK_BUY_DOM_THRESHOLD, BIDASK_SELL_DOM_THRESHOLD, BIDASK_SKIP_NEUTRAL,
)

CURRENT_DIR = Path(__file__).resolve().parent
OUTPUTS_DIR = CURRENT_DIR / "outputs"
DATA_FILE   = OUTPUTS_DIR / f"db_cluster_all_data_{DATE}.csv"
OUTPUT_FILE = OUTPUTS_DIR / f"db_cluster_bins_{DATE}.csv"

if not DATA_FILE.exists():
    raise FileNotFoundError(f"Ejecuta primero util_cluster.py. No encontrado: {DATA_FILE}")

print("=" * 80)
print("CLUSTER VOLUMEN MÁXIMO — DETECCIÓN DE SEÑALES")
print("=" * 80)

df = pd.read_csv(DATA_FILE, sep=";", decimal=",", low_memory=False)
df["timestamp"] = pd.to_datetime(df["timestamp"])
print(f"[OK] {len(df):,} velas cargadas")

# ── Condiciones para generar señal ───────────────────────────────────────────
# 1. El cluster POC tiene suficiente volumen (liquidez real)
# 2. El precio de cierre se ha alejado al menos EXPAND_POINTS del cluster POC
#    → precio > cluster + expand  →  señal SELL (precio volverá al cluster)
#    → precio < cluster - expand  →  señal BUY  (precio volverá al cluster)
# 3. (Opcional) Filtro BID/ASK sobre el flujo de órdenes de esa vela

cond_volume = df["cluster_poc_volume"] >= MIN_CLUSTER_VOLUME
cond_sell   = df["close"] >= df["cluster_poc_price"] + EXPAND_POINTS
cond_buy    = df["close"] <= df["cluster_poc_price"] - EXPAND_POINTS
cond_signal = cond_volume & (cond_sell | cond_buy)

events = df[cond_signal].copy()
print(f"[INFO] Señales brutas detectadas: {len(events):,}")

# ── Filtro BID/ASK ────────────────────────────────────────────────────────────
if FILTER_BY_BIDASK:
    def bidask_direction(row):
        ratio = row["bid_ask_ratio"]
        dist  = row["dist_to_cluster"]   # positivo → precio sobre cluster
        if ratio < BIDASK_BUY_DOM_THRESHOLD:
            # compradores agresivos → agotamiento → SELL (precio sobre cluster)
            return "SELL" if dist > 0 else "SKIP"
        elif ratio > BIDASK_SELL_DOM_THRESHOLD:
            # vendedores agresivos → agotamiento → BUY (precio bajo cluster)
            return "BUY" if dist < 0 else "SKIP"
        else:
            return "SKIP" if BIDASK_SKIP_NEUTRAL else ("SELL" if dist > 0 else "BUY")

    events["direction"] = events.apply(bidask_direction, axis=1)
    before = len(events)
    events = events[events["direction"] != "SKIP"].copy()
    print(f"[INFO] Tras filtro BID/ASK: {len(events):,} señales (eliminadas {before - len(events):,})")
else:
    events["direction"] = np.where(events["dist_to_cluster"] > 0, "SELL", "BUY")

# ── Niveles de entrada y ventanas de tiempo ──────────────────────────────────
# SELL: entrada LIMIT en close (precio ya está arriba, esperamos retorno)
# BUY:  entrada LIMIT en close
events["entry_price"] = events["close"]
events["tp_price"]    = np.where(
    events["direction"] == "SELL",
    events["entry_price"] - pd.Series([0] * len(events), index=events.index),  # placeholder
    events["entry_price"],
)
# Los TP/SL exactos los calcula strat_cluster.py; aquí solo exportamos el evento

events["start_timestamp"]        = events["timestamp"]
events["end_order_timeout"]      = events["timestamp"] + pd.Timedelta(minutes=ORDER_TIMEOUT_MINUTES)
events["end_signal_timeout"]     = events["timestamp"] + pd.Timedelta(minutes=SIGNAL_TIMEOUT_MINUTES)

# ── Guardar ──────────────────────────────────────────────────────────────────
cols = [
    "timestamp", "start_timestamp", "end_order_timeout", "end_signal_timeout",
    "direction",
    "close", "cluster_poc_price", "cluster_poc_volume", "cluster_poc_pct",
    "dist_to_cluster",
    "total_volume", "total_bid", "total_ask", "bid_ask_ratio",
    "open", "high", "low", "price_change", "price_range", "tick_count",
]
events[cols].to_csv(OUTPUT_FILE, index=False, sep=";", decimal=",")

print(f"\n[OK] Eventos guardados: {OUTPUT_FILE.name}")

# ── Estadísticas ─────────────────────────────────────────────────────────────
print("\n" + "=" * 80)
print("ESTADÍSTICAS DE SEÑALES")
print("=" * 80)
sells = events[events["direction"] == "SELL"]
buys  = events[events["direction"] == "BUY"]
print(f"  SELL: {len(sells):,}   BUY: {len(buys):,}   Total: {len(events):,}")
if len(events):
    print(f"  Cluster POC volumen medio: {events['cluster_poc_volume'].mean():.0f}")
    print(f"  Distancia media al cluster: {events['dist_to_cluster'].abs().mean():.2f} pts")
    print(f"  % del volumen en el cluster: {events['cluster_poc_pct'].mean():.1f}%")

print("\n[SUCCESS] Detección completada")
print("=" * 80)
