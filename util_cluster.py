"""
Cluster Volumen Máximo — Utilidades
Carga los ticks, construye velas de 1 segundo y calcula el perfil de volumen
rolling por nivel de precio. Exporta db_cluster_all_data_{DATE}.csv
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import timedelta

from config_cluster import (
    DATE, BAR_SECONDS, CLUSTER_WINDOW_MINUTES, PRICE_TICK
)

CURRENT_DIR = Path(__file__).resolve().parent
DATA_FILE   = CURRENT_DIR / "data" / "historic" / f"time_and_sales_nq_{DATE}.csv"
OUTPUTS_DIR = CURRENT_DIR / "outputs"
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_FILE = OUTPUTS_DIR / f"db_cluster_all_data_{DATE}.csv"

print("=" * 80)
print("CLUSTER VOLUMEN MÁXIMO — PREPROCESADO")
print("=" * 80)

# ── 1. Cargar ticks ──────────────────────────────────────────────────────────
print(f"\n[INFO] Cargando ticks: {DATA_FILE.name}")
df = pd.read_csv(DATA_FILE, sep=";", decimal=",", low_memory=False,
                 names=["timestamp", "precio", "volumen", "lado", "bid", "ask"],
                 header=None)

# Detectar si la primera fila es cabecera
if df["timestamp"].iloc[0] == "timestamp":
    df = df.iloc[1:].reset_index(drop=True)

df["timestamp"] = pd.to_datetime(df["timestamp"])
df["precio"]    = pd.to_numeric(df["precio"],  errors="coerce")
df["volumen"]   = pd.to_numeric(df["volumen"], errors="coerce")
df["bid"]       = pd.to_numeric(df["bid"],     errors="coerce")
df["ask"]       = pd.to_numeric(df["ask"],     errors="coerce")
df = df.dropna(subset=["timestamp", "precio", "volumen"])

print(f"[OK] {len(df):,} ticks  |  {df['timestamp'].min()} → {df['timestamp'].max()}")

# ── 2. Construir velas de BAR_SECONDS segundos ───────────────────────────────
print(f"\n[INFO] Construyendo velas de {BAR_SECONDS}s...")
df["bar_time"] = df["timestamp"].dt.floor(f"{BAR_SECONDS}s")
df["vol_bid"]  = df["volumen"].where(df["lado"] == "BID", 0)
df["vol_ask"]  = df["volumen"].where(df["lado"] == "ASK", 0)
df["precio_tick"] = (df["precio"] / PRICE_TICK).round() * PRICE_TICK  # redondear al tick

bars = df.groupby("bar_time").agg(
    open   = ("precio", "first"),
    high   = ("precio", "max"),
    low    = ("precio", "min"),
    close  = ("precio", "last"),
    total_volume = ("volumen", "sum"),
    total_bid    = ("vol_bid",  "sum"),
    total_ask    = ("vol_ask",  "sum"),
    tick_count   = ("volumen", "count"),
    bid_open     = ("bid", "first"),
    ask_open     = ("ask", "first"),
).reset_index()
bars.rename(columns={"bar_time": "timestamp"}, inplace=True)
bars["bid_ask_ratio"] = (bars["total_bid"] / bars["total_ask"].replace(0, np.nan)).fillna(1.0)
bars["price_change"]  = bars["close"] - bars["open"]
bars["price_range"]   = bars["high"] - bars["low"]
print(f"[OK] {len(bars):,} velas generadas")

# ── 3. Perfil de volumen rolling por nivel de precio ────────────────────────
# Para cada vela calculamos el nivel de precio con más volumen acumulado
# en los últimos CLUSTER_WINDOW_MINUTES minutos (ventana rolling sobre ticks).
print(f"\n[INFO] Calculando cluster máximo (ventana {CLUSTER_WINDOW_MINUTES} min)...")

cluster_window = timedelta(minutes=CLUSTER_WINDOW_MINUTES)
cluster_poc_price  = []
cluster_poc_volume = []
cluster_poc_pct    = []

bar_times = bars["timestamp"].values

for i, ts in enumerate(bar_times):
    ts_pd   = pd.Timestamp(ts)
    ts_from = ts_pd - cluster_window

    # Ticks dentro de la ventana
    mask = (df["timestamp"] >= ts_from) & (df["timestamp"] <= ts_pd)
    window_ticks = df.loc[mask]

    if window_ticks.empty:
        cluster_poc_price.append(np.nan)
        cluster_poc_volume.append(0)
        cluster_poc_pct.append(np.nan)
        continue

    # Acumular volumen por nivel de precio (redondeado al tick)
    vol_by_level = window_ticks.groupby("precio_tick")["volumen"].sum()
    poc_level  = vol_by_level.idxmax()
    poc_vol    = vol_by_level.max()
    total_vol  = vol_by_level.sum()

    cluster_poc_price.append(poc_level)
    cluster_poc_volume.append(poc_vol)
    cluster_poc_pct.append(poc_vol / total_vol * 100 if total_vol > 0 else 0)

bars["cluster_poc_price"]  = cluster_poc_price
bars["cluster_poc_volume"] = cluster_poc_volume
bars["cluster_poc_pct"]    = cluster_poc_pct   # % del volumen total en ese nivel

# Distancia del cierre al cluster máximo
bars["dist_to_cluster"] = bars["close"] - bars["cluster_poc_price"]

print(f"[OK] Cluster máximo calculado para {len(bars):,} velas")

# ── 4. Exportar ──────────────────────────────────────────────────────────────
bars.to_csv(OUTPUT_FILE, index=False, sep=";", decimal=",")
print(f"\n[OK] Guardado: {OUTPUT_FILE.name}")
print(f"     Velas: {len(bars):,}")
print(f"     Cluster POC medio: {bars['cluster_poc_price'].mean():.2f}")
print(f"     Distancia media al cluster: {bars['dist_to_cluster'].abs().mean():.2f} pts")

print("\n" + "=" * 80)
print("[SUCCESS] Preprocesado completado")
print("=" * 80)
