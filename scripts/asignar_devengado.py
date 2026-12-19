"""
Arma la tabla del tablero de transferencias financieras (DU 040-2021 y Leyes
31366, 31954, 32103 y 32186) con el criterio de OPPIC: devengado de cada
transferencia, separado por norma y por año.

- Años cerrados (2021 hasta el año anterior): columna DEVENGADO_<año> de la
  hoja MATRIZ de MATRIZ.xlsx (base corregida y validada por OPPIC).
- Año en curso: devengado del pipeline MEF (rubro 13, ejecucion_<año>.csv)
  por CUI, con dos reglas:
    1. Regla de normas: si un CUI está en más de una norma, el devengado del
       año va a la norma más reciente ya transferida en ese año.
    2. AJUSTES_<año>.xlsx: casos validados por OPPIC en que el rubro 13 del CUI
       incluye recursos que no son de la transferencia del MINEM.
- Control: el devengado total de una fila no debe superar lo transferido
  (tolerancia de S/ 1).

Salidas: output/tablero_transferencias.csv y output/control_transferencias.csv
"""

import os
import sys
from datetime import datetime

import pandas as pd

MATRIZ_PATH = "MATRIZ.xlsx"
ANIO = int(os.environ.get("ANIO", datetime.now().year))
AJUSTES_PATH = f"AJUSTES_{ANIO}.xlsx"
SALIDA = "output/tablero_transferencias.csv"
SALIDA_CONTROL = "output/control_transferencias.csv"
TOLERANCIA = 1.0

# Año en que se transfirieron los recursos de cada norma (valor del campo DU)
ANIO_TRANSFERENCIA = {
    "DU 040-2021": 2021,
    "LEY 31366": 2022,
    "LEY 31954": 2024,
    "LEY 32103": 2024,
    "LEY 32186": 2025,
}


def anio_norma(du):
    du_norm = str(du).upper().replace("-", " ")
    for clave, anio in ANIO_TRANSFERENCIA.items():
        if clave.replace("-", " ") in du_norm:
            return anio
    raise ValueError(f"Norma sin año de transferencia en ANIO_TRANSFERENCIA: {du}")


def ruta_ejecucion():
    for p in (f"ejecucion_{ANIO}.csv", f"output/ejecucion_{ANIO}.csv"):
        if os.path.exists(p):
            return p
    sys.exit(f"No se encontró ejecucion_{ANIO}.csv")


def main():
    base = pd.read_excel(MATRIZ_PATH, sheet_name="MATRIZ", dtype={"PROYECTO": str})
    base["PROYECTO"] = base["PROYECTO"].str.replace(r"\.0$", "", regex=True).str.strip()
    col_anio = f"DEVENGADO_{ANIO}"
    if col_anio not in base.columns:
        base[col_anio] = 0.0
    cols_dev = sorted(c for c in base.columns if c.startswith("DEVENGADO_"))
    base[cols_dev] = base[cols_dev].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    base["ANIO_TRANSFERENCIA"] = base["DU"].map(anio_norma)

    # Devengado del año en curso por CUI (rubro 13)
    eje = pd.read_csv(ruta_ejecucion(), dtype={"PRODUCTO_PROYECTO": str})
    fecha = str(eje["FECHA_ACTUALIZACION_ARCHIVO"].dropna().iloc[0]) \
        if "FECHA_ACTUALIZACION_ARCHIVO" in eje.columns and eje["FECHA_ACTUALIZACION_ARCHIVO"].notna().any() else ""
    dev_cui = eje.groupby("PRODUCTO_PROYECTO")["MONTO_DEVENGADO"].sum()

    # 1. Regla de normas: el año en curso va a la norma más reciente ya transferida
    con_cui = base["PROYECTO"].str.isdigit().fillna(False)
    base[col_anio] = 0.0
    for cui, grupo in base[con_cui].groupby("PROYECTO"):
        vigentes = grupo[grupo["ANIO_TRANSFERENCIA"] <= ANIO]
        if vigentes.empty:
            continue
        idx = vigentes["ANIO_TRANSFERENCIA"].idxmax()
        base.loc[idx, col_anio] = float(dev_cui.get(cui, 0.0))

    # 2. Ajustes validados por OPPIC
    if os.path.exists(AJUSTES_PATH):
        aj = pd.read_excel(AJUSTES_PATH, sheet_name="AJUSTES", dtype={"CUI": str}).dropna(subset=["CUI"])
        for _, a in aj.iterrows():
            m = (base["PROYECTO"] == str(a["CUI"]).strip()) & (base["DU"] == a["DU"])
            if m.sum() != 1:
                print(f"AVISO: ajuste sin fila única -> {a['DU']} / {a['CUI']}")
                continue
            tipo, monto = str(a["TIPO"]).upper(), float(a.get("MONTO") or 0)
            actual = base.loc[m, col_anio].iloc[0]
            if tipo == "CERO":
                nuevo = 0.0
            elif tipo == "DESCONTAR":
                nuevo = max(actual - monto, 0.0)
            elif tipo == "VALOR_FIJO":
                nuevo = monto
            else:
                print(f"AVISO: tipo de ajuste desconocido {tipo}")
                continue
            base.loc[m, col_anio] = nuevo
            print(f"Ajuste {tipo:<10} {a['DU']:<26} {a['CUI']}: {actual:,.2f} -> {nuevo:,.2f}")
    else:
        print(f"AVISO: no existe {AJUSTES_PATH}; no se aplican ajustes")

    base["TOTAL_DEVENGADO"] = base[cols_dev].sum(axis=1).round(2)
    base["SALDO"] = (base["TRANSFERIDO"] - base["TOTAL_DEVENGADO"]).round(2)
    base["FECHA_ACTUALIZACION_ARCHIVO"] = fecha
    base = base.drop(columns=["ANIO_TRANSFERENCIA"])

    os.makedirs("output", exist_ok=True)
    base.to_csv(SALIDA, index=False, encoding="utf-8")

    control = base.groupby("DU", sort=False).agg(
        N_INVERSIONES=("DU", "size"),
        TRANSFERIDO=("TRANSFERIDO", "sum"),
        TOTAL_DEVENGADO=("TOTAL_DEVENGADO", "sum"),
    )
    control.loc["TOTAL"] = control.sum()
    control = control.round(2)
    control.to_csv(SALIDA_CONTROL, encoding="utf-8")

    print(f"\nGuardado: {SALIDA} ({len(base)} filas). Fecha MEF: {fecha}")
    print(control.to_string())
    exceso = base[base["TOTAL_DEVENGADO"] > base["TRANSFERIDO"] + TOLERANCIA]
    if not exceso.empty:
        print("\nAVISO: filas con devengado mayor a lo transferido:")
        print(exceso[["DU", "PROYECTO", "TRANSFERIDO", "TOTAL_DEVENGADO"]].to_string(index=False))


if __name__ == "__main__":
    main()
