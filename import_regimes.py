#!/usr/bin/env python3
"""Importa os arquivos oficiais de Lucro Real e Lucro Presumido para SQLite.

Exemplo:
python3 import_regimes.py --real-url 'https://.../Lucro%20Real.zip' \
  --presumido-url 'https://.../Lucro%20Presumido.zip' --reference-date 2026-07-01
"""
from __future__ import annotations

import argparse
import csv
import io
import sqlite3
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATABASE = ROOT / "data" / "regimes.db"


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "CNPJ-regime-importer/1.0"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def cnpj_base(value: str) -> str | None:
    digits = "".join(char for char in value if char.isdigit())
    # Os arquivos podem trazer CNPJ básico (8 dígitos) ou CNPJ completo (14 dígitos).
    return digits[:8] if len(digits) in (8, 14) else None


def rows_from_zip(content: bytes):
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        names = [name for name in archive.namelist() if not name.endswith("/")]
        if not names:
            raise ValueError("O arquivo ZIP não contém dados.")
        for name in names:
            raw = archive.read(name)
            text = raw.decode("latin-1", errors="replace")
            sample = text[:4096]
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=";,|")
                reader = csv.reader(io.StringIO(text), dialect)
            except csv.Error:
                reader = csv.reader(io.StringIO(text), delimiter=";")
            yield from reader


def import_regime(connection: sqlite3.Connection, content: bytes, regime: str, source: str, reference_date: str) -> int:
    found, batch = 0, []
    for row in rows_from_zip(content):
        base = next((candidate for value in row if (candidate := cnpj_base(value))), None)
        if not base:
            continue
        batch.append((base, regime, source, reference_date))
        if len(batch) >= 5000:
            connection.executemany("INSERT OR REPLACE INTO regimes VALUES (?, ?, ?, ?)", batch)
            found += len(batch)
            batch.clear()
    if batch:
        connection.executemany("INSERT OR REPLACE INTO regimes VALUES (?, ?, ?, ?)", batch)
        found += len(batch)
    return found


def main():
    parser = argparse.ArgumentParser(description="Importador de regimes tributários da Receita Federal")
    parser.add_argument("--real-url", required=True, help="URL oficial do ZIP de Lucro Real")
    parser.add_argument("--presumido-url", required=True, help="URL oficial do ZIP de Lucro Presumido")
    parser.add_argument("--reference-date", default=str(date.today()), help="Data de referência YYYY-MM-DD")
    args = parser.parse_args()

    print("Baixando Lucro Real…")
    real = download(args.real_url)
    print("Baixando Lucro Presumido…")
    presumido = download(args.presumido_url)
    DATABASE.parent.mkdir(exist_ok=True)
    with sqlite3.connect(DATABASE) as connection:
        connection.execute("""CREATE TABLE IF NOT EXISTS regimes (
            cnpj_base TEXT PRIMARY KEY, regime TEXT NOT NULL, source TEXT NOT NULL,
            reference_date TEXT NOT NULL)""")
        connection.execute("DELETE FROM regimes WHERE source = 'Receita Federal — arquivo de regimes tributários'")
        source = "Receita Federal — arquivo de regimes tributários"
        real_count = import_regime(connection, real, "Lucro Real", source, args.reference_date)
        presumed_count = import_regime(connection, presumido, "Lucro Presumido", source, args.reference_date)
    print(f"Importação concluída: {real_count} registros de Lucro Real e {presumed_count} de Lucro Presumido.")


if __name__ == "__main__":
    main()
