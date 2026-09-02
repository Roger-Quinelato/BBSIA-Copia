"""Trava as fronteiras entre os bounded contexts de `bbsia/domain/`.

O relatorio de dominio (domain-analysis-report.md) define a regra: os tres
dominios nao se importam entre si, e a camada de dominio nao depende de `app/`
nem de `rag/` (a dependencia e sempre no sentido oposto).
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path

import pytest

from bbsia.domain.upload_workflow.service import (
    STATUS_APPROVED_PENDING_INDEX,
    STATUS_QUARANTINED_PENDING_REVIEW,
    UploadEntry,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
DOMAIN_ROOT = REPO_ROOT / "bbsia" / "domain"
DOMINIOS = ("catalogo", "document_library", "upload_workflow")


def _modulos_importados(path: Path) -> Iterator[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield node.module


def _arquivos_do_dominio(dominio: str) -> list[Path]:
    return sorted((DOMAIN_ROOT / dominio).rglob("*.py"))


def test_dominios_esperados_existem():
    """Guarda contra o teste virar vacuo se um dominio for renomeado."""
    encontrados = {p.name for p in DOMAIN_ROOT.iterdir() if p.is_dir() and not p.name.startswith("__")}
    assert encontrados == set(DOMINIOS), f"Dominios em bbsia/domain/ mudaram: {sorted(encontrados)}"
    for dominio in DOMINIOS:
        assert _arquivos_do_dominio(dominio), f"Dominio {dominio} sem arquivos .py"


@pytest.mark.parametrize("dominio", DOMINIOS)
def test_dominio_nao_importa_outro_dominio(dominio: str):
    outros = [f"bbsia.domain.{nome}" for nome in DOMINIOS if nome != dominio]
    for arquivo in _arquivos_do_dominio(dominio):
        for modulo in _modulos_importados(arquivo):
            for outro in outros:
                assert not modulo.startswith(outro), (
                    f"{arquivo.relative_to(REPO_ROOT)} importa {modulo}: "
                    f"os dominios devem se comunicar por interfaces explicitas, nao por import direto."
                )


@pytest.mark.parametrize("dominio", DOMINIOS)
def test_dominio_nao_depende_de_app_nem_rag(dominio: str):
    for arquivo in _arquivos_do_dominio(dominio):
        for modulo in _modulos_importados(arquivo):
            assert not modulo.startswith(("bbsia.app", "bbsia.rag")), (
                f"{arquivo.relative_to(REPO_ROOT)} importa {modulo}: "
                f"a camada de dominio nao pode depender de app/ nem de rag/."
            )


def test_upload_entry_roundtrip_preserva_campos_desconhecidos():
    payload = {
        "area": "juridico",
        "assuntos": ["lgpd"],
        "status": STATUS_QUARANTINED_PENDING_REVIEW,
        "sha256": "abc123",
        "campo_futuro": "preservar",
    }
    assert UploadEntry.from_dict(payload).to_dict() == payload


def test_upload_entry_to_dict_omite_campos_ausentes():
    """Consumidores leem com `.get(chave, default)`; uma chave `None` anularia o default."""
    entry = UploadEntry(area="geral", assuntos=["geral"])
    assert entry.to_dict() == {"area": "geral", "assuntos": ["geral"]}


def test_upload_entry_approve_troca_quarentena_por_aprovado():
    entry = UploadEntry.from_dict(
        {
            "area": "geral",
            "assuntos": ["geral"],
            "status": STATUS_QUARANTINED_PENDING_REVIEW,
            "quarantine_path": "uploads/quarantine/doc.pdf",
        }
    )
    aprovado = entry.approve("uploads/approved/doc.pdf")

    assert aprovado.status == STATUS_APPROVED_PENDING_INDEX
    assert aprovado.approved_path == "uploads/approved/doc.pdf"
    assert aprovado.approved_at
    assert "quarantine_path" not in aprovado.to_dict()
    # a entrada original nao e mutada
    assert entry.status == STATUS_QUARANTINED_PENDING_REVIEW


def test_upload_entry_approve_recusa_fora_da_quarentena():
    entry = UploadEntry.from_dict({"area": "geral", "assuntos": ["geral"], "status": STATUS_APPROVED_PENDING_INDEX})
    with pytest.raises(ValueError, match="quarentena"):
        entry.approve("uploads/approved/doc.pdf")
