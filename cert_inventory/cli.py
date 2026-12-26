"""Interface de linha de comando do analisador."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

from .analyzer import InventoryError, analyze, read_inventory, summarize


def _date_arg(value: str) -> date:
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("use uma data no formato YYYY-MM-DD") from exc
    if parsed.isoformat() != value:
        raise argparse.ArgumentTypeError("use exatamente o formato YYYY-MM-DD")
    return parsed


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m cert_inventory",
        description="Analisa offline um CSV de inventário fictício de certificados.",
    )
    parser.add_argument("csv_file", type=Path, help="caminho do inventário CSV")
    parser.add_argument("--as-of", type=_date_arg, default=date.today(), metavar="YYYY-MM-DD",
                        help="data de referência (padrão: data local de execução)")
    parser.add_argument("--warn-days", type=int, default=30, metavar="N",
                        help="janela inclusiva de alerta em dias (padrão: 30; mínimo: 0)")
    parser.add_argument("--format", choices=("table", "json", "csv"), default="table",
                        help="formato do relatório (padrão: table)")
    return parser


def _table(certificates: list, summary: dict[str, int], as_of: date, warn_days: int) -> str:
    headers = ("ID", "Nome", "Expira em", "Dias", "Status", "Ambiente")
    rows = [(c.id, c.common_name, c.expires_on.isoformat(), str(c.days_remaining), c.status, c.environment)
            for c in certificates]
    widths = [max(len(headers[i]), *(len(row[i]) for row in rows)) for i in range(len(headers))]
    line = "-+-".join("-" * width for width in widths)
    output = [" | ".join(headers[i].ljust(widths[i]) for i in range(len(headers))), line]
    output.extend(" | ".join(row[i].ljust(widths[i]) for i in range(len(headers))) for row in rows)
    output += ["", f"Referência: {as_of.isoformat()} | Alerta: {warn_days} dia(s)",
               "Resumo: " + ", ".join(f"{key}={value}" for key, value in summary.items())]
    return "\n".join(output)


def _csv(certificates: list) -> str:
    from io import StringIO
    stream = StringIO(newline="")
    fields = ("id", "common_name", "subject", "issuer", "valid_from", "expires_on", "environment", "owner", "notes", "status", "days_remaining")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for cert in certificates:
        writer.writerow(cert.as_dict())
    return stream.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.warn_days < 0:
        parser.error("--warn-days deve ser maior ou igual a zero")
    try:
        inventory = read_inventory(args.csv_file)
        results = analyze(inventory, args.as_of, args.warn_days)
    except InventoryError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    totals = summarize(results)
    if args.format == "json":
        payload = {"as_of": args.as_of.isoformat(), "warning_days": args.warn_days,
                   "summary": totals, "certificates": [item.as_dict() for item in results]}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    elif args.format == "csv":
        sys.stdout.write(_csv(results))
        print("Resumo: " + ", ".join(f"{key}={value}" for key, value in totals.items()), file=sys.stderr)
    else:
        print(_table(results, totals, args.as_of, args.warn_days))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
