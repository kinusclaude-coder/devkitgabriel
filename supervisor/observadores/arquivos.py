"""Observador do sistema de arquivos.

Tira uma "foto" da pasta antes e depois da execução e compara as duas.
Só lê arquivos; nunca escreve na pasta observada.
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from ..modelos import agora

IGNORAR_PADRAO = [
    ".git",
    ".git/*",
    "node_modules",
    "node_modules/*",
    "__pycache__",
    "*/__pycache__",
    "*/__pycache__/*",
    "__pycache__/*",
    ".venv",
    ".venv/*",
    ".DS_Store",
    "*/.DS_Store",
]

LIMITE_HASH_BYTES = 20 * 1024 * 1024


def _ignorado(relativo: str, padroes: Iterable[str]) -> bool:
    return any(fnmatch.fnmatch(relativo, p) for p in padroes)


def _assinatura(caminho: Path) -> str:
    info = caminho.stat()
    if info.st_size > LIMITE_HASH_BYTES:
        return f"tamanho:{info.st_size}:mtime:{info.st_mtime_ns}"
    h = hashlib.sha256()
    with caminho.open("rb") as f:
        for bloco in iter(lambda: f.read(65536), b""):
            h.update(bloco)
    return "sha256:" + h.hexdigest()


def fotografar(pasta: Path, ignorar: Optional[List[str]] = None) -> Dict:
    """Devolve {"momento", "pasta", "arquivos": {caminho_relativo: assinatura}}."""
    pasta = Path(pasta).resolve()
    padroes = IGNORAR_PADRAO + list(ignorar or [])
    arquivos: Dict[str, str] = {}
    for raiz, dirs, nomes in os.walk(pasta):
        rel_raiz = os.path.relpath(raiz, pasta)
        rel_raiz = "" if rel_raiz == "." else rel_raiz
        dirs[:] = [
            d for d in dirs if not _ignorado(os.path.join(rel_raiz, d) if rel_raiz else d, padroes)
        ]
        for nome in nomes:
            relativo = os.path.join(rel_raiz, nome) if rel_raiz else nome
            if _ignorado(relativo, padroes):
                continue
            caminho = Path(raiz) / nome
            if caminho.is_symlink() or not caminho.is_file():
                continue
            try:
                arquivos[relativo] = _assinatura(caminho)
            except OSError:
                arquivos[relativo] = "ilegivel"
    return {"momento": agora(), "pasta": str(pasta), "arquivos": arquivos}


def comparar(antes: Dict, depois: Dict) -> Dict[str, List[str]]:
    a, d = antes["arquivos"], depois["arquivos"]
    return {
        "criados": sorted(set(d) - set(a)),
        "modificados": sorted(k for k in set(a) & set(d) if a[k] != d[k]),
        "apagados": sorted(set(a) - set(d)),
    }


def salvar(foto: Dict, destino: Path) -> None:
    Path(destino).write_text(json.dumps(foto, ensure_ascii=False, indent=1), encoding="utf-8")


def carregar(origem: Path) -> Dict:
    return json.loads(Path(origem).read_text(encoding="utf-8"))
