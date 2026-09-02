from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_UPLOADS_DIR = REPO_ROOT / "uploads"
DEFAULT_UPLOAD_QUARANTINE_DIR = DEFAULT_UPLOADS_DIR / "quarantine"
DEFAULT_UPLOAD_APPROVED_DIR = DEFAULT_UPLOADS_DIR / "approved"
DEFAULT_UPLOAD_METADATA_FILE = DEFAULT_UPLOADS_DIR / "metadata_uploads.json"

QUARANTINE_STATUS_PREFIX = "quarantined_"
STATUS_QUARANTINED_PENDING_REVIEW = "quarantined_pending_review"
STATUS_QUARANTINED_PROMPT_REVIEW = "quarantined_prompt_review"
STATUS_APPROVED_PENDING_INDEX = "approved_pending_index"

# Campos com significado de dominio; qualquer outra chave do JSON vai para `extras`
# (mantem compatibilidade com metadados gravados por versoes anteriores).
_KNOWN_FIELDS = frozenset(
    {
        "area",
        "assuntos",
        "status",
        "original_filename",
        "stored_filename",
        "quarantine_path",
        "approved_path",
        "sha256",
        "size_bytes",
        "page_count",
        "extracted_chars",
        "prompt_injection_findings",
        "uploaded_at",
        "approved_at",
    }
)


@dataclass
class UploadEntry:
    """Um PDF em transito no fluxo de upload: quarentena -> aprovacao -> indexacao.

    Entidade do dominio UploadWorkflow. O `status` aqui e operacional
    (`quarantined_*`, `approved_pending_index`) e nao tem relacao com o `status`
    editorial do catalogo de solucoes (`publicada`, `rascunho`).
    """

    area: str = "geral"
    assuntos: list[str] = field(default_factory=lambda: ["geral"])
    status: str | None = None
    original_filename: str | None = None
    stored_filename: str | None = None
    quarantine_path: str | None = None
    approved_path: str | None = None
    sha256: str | None = None
    size_bytes: int | None = None
    page_count: int | None = None
    extracted_chars: int | None = None
    prompt_injection_findings: list[str] = field(default_factory=list)
    uploaded_at: str | None = None
    approved_at: str | None = None
    extras: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> UploadEntry:
        known = {key: value for key, value in payload.items() if key in _KNOWN_FIELDS}
        extras = {key: value for key, value in payload.items() if key not in _KNOWN_FIELDS}
        entry = cls(**known, extras=extras)
        if entry.area is None:
            entry.area = "geral"
        if not entry.assuntos:
            entry.assuntos = ["geral"]
        return entry

    def to_dict(self) -> dict[str, Any]:
        """Serializa omitindo campos ausentes.

        Omitir e importante: os consumidores leem com `entry.get(chave, default)`,
        e uma chave presente com valor `None` anularia o default deles.
        """
        payload: dict[str, Any] = {"area": self.area, "assuntos": list(self.assuntos)}
        optional = {
            "status": self.status,
            "original_filename": self.original_filename,
            "stored_filename": self.stored_filename,
            "quarantine_path": self.quarantine_path,
            "approved_path": self.approved_path,
            "sha256": self.sha256,
            "size_bytes": self.size_bytes,
            "page_count": self.page_count,
            "extracted_chars": self.extracted_chars,
            "uploaded_at": self.uploaded_at,
            "approved_at": self.approved_at,
        }
        payload.update({key: value for key, value in optional.items() if value is not None})
        if self.prompt_injection_findings:
            payload["prompt_injection_findings"] = list(self.prompt_injection_findings)
        payload.update(self.extras)
        return payload

    def is_quarantined(self) -> bool:
        return str(self.status or "").strip().startswith(QUARANTINE_STATUS_PREFIX)

    def approve(self, approved_path: str, approved_at: str | None = None) -> UploadEntry:
        """Transicao quarentena -> aprovado. Nao muta a entrada original."""
        if not self.is_quarantined():
            raise ValueError(f"Upload nao esta em quarentena (status={self.status!r}).")
        approved = UploadEntry.from_dict(self.to_dict())
        approved.status = STATUS_APPROVED_PENDING_INDEX
        approved.approved_at = approved_at or datetime.now(timezone.utc).isoformat()
        approved.approved_path = approved_path
        approved.quarantine_path = None
        return approved


def normalize_upload_doc_name(doc_name: str) -> str:
    normalized = (doc_name or "").strip().replace("\\", "/")
    parts = [part for part in normalized.split("/") if part]
    if not parts:
        return "uploads/desconhecido.pdf"
    if parts[0] == "uploads":
        return "/".join(parts)
    return f"uploads/{parts[-1]}"


def load_upload_metadata(path: str | Path | None = None) -> dict[str, dict[str, Any]]:
    metadata_path = Path(path) if path is not None else DEFAULT_UPLOAD_METADATA_FILE
    if not metadata_path.is_absolute():
        metadata_path = REPO_ROOT / metadata_path
    if not metadata_path.exists():
        return {}
    try:
        data = json.loads(metadata_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_upload_metadata(data: dict[str, dict[str, Any]], path: str | Path | None = None) -> None:
    metadata_path = Path(path) if path is not None else DEFAULT_UPLOAD_METADATA_FILE
    if not metadata_path.is_absolute():
        metadata_path = REPO_ROOT / metadata_path
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def update_upload_metadata_entry(
    doc_name: str,
    area: str,
    assuntos: list[str],
    extra: dict[str, Any] | None = None,
    path: str | Path | None = None,
) -> None:
    metadata = load_upload_metadata(path)
    key = normalize_upload_doc_name(doc_name)
    entry = UploadEntry.from_dict(
        {
            "area": area.strip(),
            "assuntos": [a.strip() for a in assuntos if a.strip()] or ["geral"],
            **(extra or {}),
        }
    )
    metadata[key] = entry.to_dict()
    save_upload_metadata(metadata, path)
