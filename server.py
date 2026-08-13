#!/usr/bin/env python3
"""Servidor local da consulta de regime tributário.

Execute: python3 server.py
Abra: http://localhost:8000
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
STATIC_DIRECTORY = ROOT / "outputs" if (ROOT / "outputs").exists() else ROOT
DATABASE = ROOT / "data" / "regimes.db"
CNPJ_API = "https://brasilapi.com.br/api/cnpj/v1/{}"


def database_regime(cnpj: str) -> dict | None:
    if not DATABASE.exists():
        return None
    with sqlite3.connect(DATABASE) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute(
            """SELECT regime, source, reference_date
               FROM regimes WHERE cnpj_base = ?
               ORDER BY reference_date DESC LIMIT 1""",
            (cnpj[:8],),
        ).fetchone()
    return dict(row) if row else None


def public_cnpj(cnpj: str) -> dict:
    request = Request(CNPJ_API.format(cnpj), headers={
        "Accept": "application/json",
        "User-Agent": "Consulta-Regime-Tributario/1.0",
    })
    with urlopen(request, timeout=12) as response:
        return json.load(response)


def yes(value: object) -> bool:
    return value is True or str(value).upper() == "S"


def response_for(cnpj: str) -> dict:
    local = database_regime(cnpj)
    try:
        public = public_cnpj(cnpj)
    except HTTPError as error:
        if error.code == 404:
            raise LookupError("CNPJ não encontrado.") from error
        raise ConnectionError("A consulta pública está indisponível no momento.") from error
    except URLError as error:
        raise ConnectionError("A consulta pública está indisponível no momento.") from error

    company = public.get("razao_social") or public.get("nome_fantasia")
    # MEI e Simples são opções atuais e prevalecem sobre eventuais dados históricos locais.
    if yes(public.get("opcao_pelo_mei")):
        return {"razaoSocial": company, "regimeTributario": "MEI", "fonte": "Receita Federal — dados públicos"}
    if yes(public.get("opcao_pelo_simples")):
        return {"razaoSocial": company, "regimeTributario": "Simples Nacional", "fonte": "Receita Federal — dados públicos"}
    if local:
        reference = f"; referência {local['reference_date']}" if local["reference_date"] else ""
        return {"razaoSocial": company, "regimeTributario": local["regime"], "fonte": f"{local['source']}{reference}"}
    return {
        "razaoSocial": company,
        "regimeTributario": "Regime Normal",
        "fonte": "Receita Federal — dados públicos",
    }


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC_DIRECTORY), **kwargs)

    def do_GET(self):
        match = re.fullmatch(r"/api/cnpj/(\d{14})", self.path)
        if not match:
            if self.path == "/":
                self.path = "/consulta-cnpj.html"
            return super().do_GET()
        try:
            payload, status = response_for(match.group(1)), 200
        except LookupError as error:
            payload, status = {"erro": str(error)}, 404
        except ValueError as error:
            payload, status = {"erro": str(error)}, 422
        except ConnectionError as error:
            payload, status = {"erro": str(error)}, 503
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(json.dumps(payload, ensure_ascii=False).encode("utf-8"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8011"))
    print(f"Consulta disponível na porta {port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
