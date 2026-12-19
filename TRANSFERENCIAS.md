# Tablero de transferencias financieras (DU 040-2021 y Leyes 31366, 31954, 32103 y 32186)

Fuente del tablero en Power BI: `output/tablero_transferencias.csv` (una fila por inversión y norma).

## Archivos

- `MATRIZ.xlsx`, hoja **MATRIZ**: base corregida de OPPIC (versión 19.10.26). 201 filas; atributos, enlaces a RM, convenio y Formato 12-B, PIM DYT, transferido y devengado por año. El CUI se lee de la columna `PROYECTO`.
- `AJUSTES_2026.xlsx`: casos validados por OPPIC en que el rubro 13 del CUI incluye recursos que no son de la transferencia del MINEM. Tipos: `CERO`, `DESCONTAR` (resta `MONTO`) y `VALOR_FIJO`.
- `scripts/asignar_devengado.py`: arma la tabla del tablero.

## Criterio de devengado (OPPIC)

Devengado de cada transferencia: solo la fuente Donaciones y Transferencias (rubro 13) de la entidad que recibió los recursos, separado por norma y por año.

1. **Años cerrados (2021 hasta el año anterior):** columnas `DEVENGADO_<año>` de la hoja MATRIZ.
2. **Año en curso:** pipeline MEF (`ejecucion_<año>.csv`, rubro 13) por CUI, con:
   - **Regla de normas:** si un CUI está en más de una norma, el devengado del año va a la norma más reciente ya transferida en ese año (hoy: 2405351, 2470712, 2472956 y 2488698).
   - **Ajustes** de `AJUSTES_<año>.xlsx`.
3. **Control:** ninguna fila debe tener devengado mayor a lo transferido (tolerancia S/ 1). Los totales por norma quedan en `output/control_transferencias.csv`.

Cifras de control con la base al 19.10.26: 201 inversiones, S/ 366 957 033,04 transferidos y S/ 278 917 468,69 devengados. Con datos posteriores solo cambia el devengado del año en curso.

## Flujo diario (`matriz-anual.yml`)

`extraer_ejecucion_anio_actual.py` → `asignar_devengado.py` → commit de `output/`.

## Cierre de año

1. OPPIC completa la columna `DEVENGADO_<año>` de la hoja MATRIZ con los valores finales.
2. Crear `AJUSTES_<año nuevo>.xlsx` con la misma estructura.
3. Si se agrega una norma nueva, registrar su año de transferencia en `ANIO_TRANSFERENCIA` dentro de `asignar_devengado.py`.
