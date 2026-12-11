# Datos crudos

Los archivos de esta carpeta no se editan nunca. Todo lo que el libro usa se
reconstruye a partir de ellos con los scripts de `code/python/`, que escriben en
`data/processed/`.

| Archivo | Qué es | Lo usa |
|:--------|:-------|:-------|
| `SW2001_Data.xlsx` | Muestra trimestral de Stock y Watson (2001): inflación, desempleo y tasa de fondos federales, 1960Q1 a 2000Q4. | @sec-svar, @sec-bvar |
| `BQ1989_Data.xlsx` | Muestra trimestral de Blanchard y Quah (1989): crecimiento del PBI y desempleo. | @sec-svar |
| `Uhlig2005_Data.xlsx` | Muestra mensual de Uhlig (2005): PBI real interpolado, deflactor, precios de materias primas, reservas y tasa de fondos, 1965M1 a 2003M12. | reservada para las restricciones de signo |
| `peru_mensual_bcrp.csv` | Series mensuales del BCRP: PBI desestacionalizado (`PN01773AM`), IPC de Lima (`PN38705PM`), tipo de cambio (`PN01210PM`) y tasa de referencia (`PD04722MM`). | ejercicios de @sec-datos |
| `peru_trimestral_bcrp.csv` | PBI real trimestral del BCRP (`PN02538AQ`), en millones de soles de 2007, sin desestacionalizar, 1979T1 a 2026T2. | @sec-datos, @sec-tendencias |
| `peru_macrofiscal_bcrp.csv` | Modelo macrofiscal del BCRP en niveles trimestrales: índice de precios de exportación (`PN38915BM`) e ingresos corrientes del gobierno general en términos reales (`PN38689FM`), promedios trimestrales de series mensuales, y PBI real (`PN02538AQ`), 1996T1 a 2026T2, tal como los guarda la descarga de la API del BCRP. | @sec-pronostico |
| `fred_DEXUSEU.csv` | Tipo de cambio diario, dólares por euro (FRED `DEXUSEU`); los feriados vienen vacíos. | @sec-datos |
| `fred_UNRATENSA.csv` | Tasa de desempleo de EE.UU., en por ciento, sin desestacionalizar (FRED `UNRATENSA`); falta octubre de 2025 por el cierre del gobierno federal. | @sec-datos |
| `fred_FEDFUNDS.csv` | Tasa efectiva de fondos federales, promedio mensual, en por ciento (FRED `FEDFUNDS`). | @sec-datos |
| `fred_GDPC1.csv` | PBI real de EE.UU., miles de millones de dólares encadenados de 2017, desestacionalizado y anualizado (FRED `GDPC1`). | @sec-datos, @sec-pronostico, @sec-estado, @sec-tendencias |
| `fred_GDPPOT.csv` | PBI potencial real de EE.UU. estimado por la Oficina de Presupuesto del Congreso (CBO), mismas unidades (FRED `GDPPOT`); FRED lo sirve con la proyección hasta 2036. | @sec-tendencias |
| `fred_USRECQ.csv` | Indicador trimestral de recesión del NBER: 1 desde el trimestre siguiente al pico hasta el valle (FRED `USRECQ`). | @sec-tendencias |
| `fred_USREC.csv` | El mismo indicador por meses (FRED `USREC`). | @sec-estado |
| `fred_CPIAUCNS.csv` | Índice de precios al consumidor de EE.UU., 1982-84 = 100, sin desestacionalizar (FRED `CPIAUCNS`); falta octubre de 2025. | @sec-prelim |
| `fred_PCEPI.csv` | Índice de precios del gasto de consumo personal, 2017 = 100, desestacionalizado (FRED `PCEPI`). | @sec-prelim, @sec-pronostico, @sec-estado |
| `fred_ND000334Q.csv` | PBI real de EE.UU., miles de millones de dólares encadenados de 2017, sin desestacionalizar ni anualizar (FRED `ND000334Q`). | @sec-datos |
| `fred_NFCI.csv` | Índice nacional de condiciones financieras de la Fed de Chicago (FRED `NFCI`), promedio trimestral de la serie semanal tal como lo sirve FRED (`fredgraph.csv?id=NFCI&fq=Quarterly&fam=avg`); positivo cuando las condiciones son más estrictas que el promedio. | @sec-pronostico |
| `fredmd_2026-07.csv` | Base FRED-MD de McCracken y Ng (2016), edición de julio de 2026: 126 series mensuales de EE.UU. hasta junio de 2026, con el código de transformación de cada una en la segunda fila. | @sec-ml |
| `database_peru.xlsx` | Base trimestral del BCRP, **no versionada** por su tamaño (11 MB). | @sec-var |

Los tres primeros vienen de los materiales de replicación de cada artículo. Los
archivos `fred_*.csv` son el CSV que sirve FRED, tal cual
(`https://fred.stlouisfed.org/graph/fredgraph.csv?id=<CÓDIGO>`, sin registro), y
las series del BCRP se descargan de su API; la celda de descarga del capítulo 1
muestra cómo, y los scripts de `code/python/` documentan códigos y unidades.

`data/processed/` sí se versiona: son CSV pequeños que permiten compilar el libro
sin los archivos crudos, incluida la base peruana de 11 MB que queda fuera.

Para reconstruirlos:

```bash
uv run python code/python/build_us_data.py
uv run python code/python/build_peru_data.py
uv run python code/python/build_ml_backtest.py   # capítulo 11, unos diez minutos
```
