"""Build the quarterly Peruvian series used in the book.

Reads the raw workbook (BCRP data) and writes a small tidy CSV that the
chapters read. Raw data is never edited: everything downstream is rebuilt from
`data/raw/` by running this script.

    uv run python code/python/build_peru_data.py
"""

from __future__ import annotations

import pandas as pd

from macrobook import data_path

RAW_FILE = "database_peru.xlsx"
SHEET = "domestic"
COLUMNS = {"gdp": "gdp", "inf": "inf", "mpr": "mpr"}
OUTPUT = "peru_domestic.csv"


def build() -> pd.DataFrame:
    raw = pd.read_excel(data_path(RAW_FILE, raw=True), sheet_name=SHEET)
    raw["date"] = pd.PeriodIndex(pd.to_datetime(raw["date"]), freq="Q")
    table = raw.set_index("date")[list(COLUMNS)].rename(columns=COLUMNS).dropna()
    table.index.name = "date"
    return table


MONTHLY_RAW = "peru_mensual_bcrp.csv"
MONTHLY_COLUMNS = {"pbi": "gdp_sa", "ipc": "cpi", "tc": "fx", "tpm": "mpr"}
MONTHLY_OUTPUT = "peru_monthly.csv"


def build_monthly() -> pd.DataFrame:
    """Monthly BCRP series: GDP index (seasonally adjusted) and the CPI.

    Codes: PN01773AM (monthly GDP index, 2007 = 100, seasonally adjusted by
    the BCRP), PN38705PM (consumer price index of Metropolitan Lima, NOT
    seasonally adjusted), PN01210PM (exchange rate) and PD04722MM (policy
    rate).
    """
    raw = pd.read_csv(data_path(MONTHLY_RAW, raw=True), parse_dates=["date"])
    raw["date"] = pd.PeriodIndex(raw["date"], freq="M")
    table = raw.set_index("date")[list(MONTHLY_COLUMNS)]
    return table.rename(columns=MONTHLY_COLUMNS)


QUARTERLY_RAW = "peru_trimestral_bcrp.csv"
QUARTERLY_OUTPUT = "peru_quarterly.csv"


def build_quarterly() -> pd.DataFrame:
    """Quarterly real GDP, NOT seasonally adjusted.

    Code PN02538AQ: real GDP in millions of 2007 soles, as published
    by the BCRP (national accounts, not seasonally adjusted). The raw
    file keeps the date of the first day of each quarter.
    """
    raw = pd.read_csv(data_path(QUARTERLY_RAW, raw=True),
                      parse_dates=["date"])
    raw["date"] = pd.PeriodIndex(raw["date"], freq="Q")
    return raw.set_index("date").rename(columns={"pbi": "gdp_nsa"})


MACROFISCAL_RAW = "peru_macrofiscal_bcrp.csv"
MACROFISCAL_COLUMNS = {"ipx": "export_prices", "pbi": "gdp",
                       "icgg": "revenue"}
MACROFISCAL_OUTPUT = "peru_macrofiscal.csv"


def build_macrofiscal() -> pd.DataFrame:
    """Quarterly levels of the macro-fiscal model (chapter 6).

    Codes: PN38915BM (export price index, monthly, averaged to the
    quarter), PN02538AQ (real GDP, quarterly, millions of 2007 soles,
    not seasonally adjusted) and PN38689FM (current revenue of the
    general government in real terms, monthly, averaged to the
    quarter), as the BCRP API serves them. The raw file dates each
    quarter by its last month.
    """
    raw = pd.read_csv(data_path(MACROFISCAL_RAW, raw=True),
                      parse_dates=["date"])
    raw["date"] = pd.PeriodIndex(raw["date"], freq="Q")
    table = raw.set_index("date")[list(MACROFISCAL_COLUMNS)]
    return table.rename(columns=MACROFISCAL_COLUMNS)


def write(table: pd.DataFrame, output: str) -> None:
    target = data_path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(target, float_format="%.6f")
    print(f"{len(table)} obs, {table.index[0]} a {table.index[-1]}"
          f" -> {target}")


if __name__ == "__main__":
    write(build(), OUTPUT)
    write(build_monthly(), MONTHLY_OUTPUT)
    write(build_quarterly(), QUARTERLY_OUTPUT)
    write(build_macrofiscal(), MACROFISCAL_OUTPUT)
