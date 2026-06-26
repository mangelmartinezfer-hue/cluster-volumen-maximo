# -*- coding: utf-8 -*-
"""
Cluster Volumen Maximo - Pipeline principal
Ejecuta: util_cluster -> find_clusters -> strat_cluster
"""
import os
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

import subprocess
import sys
from pathlib import Path

CURRENT_DIR = Path(__file__).resolve().parent
STEPS = [
    ("util_cluster.py",  "Preprocesado de ticks y cálculo del cluster máximo"),
    ("find_clusters.py", "Detección de señales de entrada"),
    ("strat_cluster.py", "Backtest de la estrategia"),
]

print("=" * 80)
print("CLUSTER VOLUMEN MÁXIMO — PIPELINE COMPLETO")
print("=" * 80)

for script, desc in STEPS:
    print(f"\n{'-'*80}")
    print(f"[PASO] {desc}")
    print(f"{'-'*80}")
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(
        [sys.executable, "-X", "utf8", str(CURRENT_DIR / script)],
        cwd=str(CURRENT_DIR),
        env=env,
    )
    if result.returncode != 0:
        print(f"\n[ERROR] Falló {script} (código {result.returncode}). Abortando.")
        sys.exit(result.returncode)

print("\n" + "=" * 80)
print("[SUCCESS] Pipeline completado")
print("=" * 80)
