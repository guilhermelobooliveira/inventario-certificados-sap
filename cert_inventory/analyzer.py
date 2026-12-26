"""Validação e classificação de registros CSV sem dependências externas."""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable, TextIO

REQUIRED_COLUMNS = ("id", "common_name", "subject", "issuer", "valid_from", "expires_on", "environment", "owner", "notes")


class InventoryError(ValueError):
    """Erro de formato ou conteúdo do inventário."""


@dataclass(frozen=True)
class Certificate:
    id: str
    common_name: str
    subject: str
    issuer: str
    valid_from: date
    expires_on: date
    environment: str
    owner: str
    notes: str
    status: str = ""
    days_remaining: int = 0

    def as_dict(self) -> dict[str, str | int]:
        result = asdict(self)
        result["valid_from"] = self.valid_from.isoformat()
        result["expires_on"] = self.expires_on.isoformat()
        return result


def _parse_iso_date(value: str, column: str, line: int) -> date:
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise InventoryError(f"linha {line}: '{column}' deve usar data ISO YYYY-MM-DD; recebido {value!r}.") from exc
    if parsed.isoformat() != value:
        raise InventoryError(f"linha {line}: '{column}' deve usar exatamente YYYY-MM-DD; recebido {value!r}.")
    return parsed


def read_inventory(source: str | Path | TextIO) -> list[Certificate]:
    """Lê e valida o CSV inteiro. Em caso de erro, não retorna relatório parcial."""
    close_after = not hasattr(source, "read")
    try:
        handle = open(source, "r", encoding="utf-8-sig", newline="") if close_after else source
        try:
            reader = csv.DictReader(handle, strict=True)
            if reader.fieldnames is None:
                raise InventoryError("CSV vazio ou sem cabeçalho.")
            headers = [h.strip() if h is not None else "" for h in reader.fieldnames]
            if len(set(headers)) != len(headers):
                raise InventoryError("Cabeçalho contém colunas duplicadas.")
            missing = [name for name in REQUIRED_COLUMNS if name not in headers]
            if missing:
                raise InventoryError("Colunas obrigatórias ausentes: " + ", ".join(missing) + ".")
            reader.fieldnames = headers
            records: list[Certificate] = []
            seen_ids: set[str] = set()
            for line, raw in enumerate(reader, start=2):
                if None in raw:
                    raise InventoryError(f"linha {line}: há mais campos do que colunas no cabeçalho.")
                row = {key: (value or "").strip() for key, value in raw.items()}
                if not any(row.values()):
                    continue
                for col in REQUIRED_COLUMNS:
                    if not row.get(col):
                        raise InventoryError(f"linha {line}: campo obrigatório '{col}' vazio.")
                if row["id"] in seen_ids:
                    raise InventoryError(f"linha {line}: id duplicado {row['id']!r}.")
                seen_ids.add(row["id"])
                valid_from = _parse_iso_date(row["valid_from"], "valid_from", line)
                expires_on = _parse_iso_date(row["expires_on"], "expires_on", line)
                if expires_on < valid_from:
                    raise InventoryError(f"linha {line}: expires_on é anterior a valid_from.")
                records.append(Certificate(
                    id=row["id"], common_name=row["common_name"], subject=row["subject"],
                    issuer=row["issuer"], valid_from=valid_from, expires_on=expires_on,
                    environment=row["environment"], owner=row["owner"], notes=row["notes"],
                ))
            if not records:
                raise InventoryError("O CSV não contém registros de certificados.")
            return records
        finally:
            if close_after:
                handle.close()
    except OSError as exc:
        raise InventoryError(f"não foi possível ler o arquivo: {exc}") from exc
    except csv.Error as exc:
        raise InventoryError(f"CSV inválido: {exc}") from exc


def analyze(certificates: Iterable[Certificate], as_of: date, warning_days: int = 30) -> list[Certificate]:
    """Classifica cada registro em relação à data informada, inclusivamente."""
    if warning_days < 0:
        raise ValueError("warning_days deve ser maior ou igual a zero.")
    cutoff = as_of + timedelta(days=warning_days)
    analyzed = []
    for cert in certificates:
        remaining = (cert.expires_on - as_of).days
        if cert.expires_on < as_of:
            status = "EXPIRADO"
        elif cert.valid_from > as_of:
            status = "AINDA_NAO_VALIDO"
        elif cert.expires_on <= cutoff:
            status = "VENCE_EM_BREVE"
        else:
            status = "VALIDO"
        analyzed.append(Certificate(**{**asdict(cert), "status": status, "days_remaining": remaining}))
    return analyzed


def summarize(certificates: Iterable[Certificate]) -> dict[str, int]:
    summary = {"total": 0, "EXPIRADO": 0, "VENCE_EM_BREVE": 0, "VALIDO": 0, "AINDA_NAO_VALIDO": 0}
    for cert in certificates:
        summary["total"] += 1
        summary[cert.status] += 1
    return summary
