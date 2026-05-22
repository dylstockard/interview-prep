"""Read the candidate's background materials from local files (.txt/.md/.pdf)."""

from __future__ import annotations

from pathlib import Path

TEXT_SUFFIXES = {".txt", ".md", ".markdown", ".rst"}


def read_file(path: Path) -> str:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _read_pdf(path)
    if suffix in TEXT_SUFFIXES or suffix == "":
        return path.read_text(encoding="utf-8", errors="replace")
    # Unknown extension: try as text.
    return path.read_text(encoding="utf-8", errors="replace")


def _read_pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    return "\n".join((page.extract_text() or "") for page in reader.pages).strip()


def gather_materials(paths: list[Path]) -> str:
    """Concatenate the text of several files into one labelled blob for the agent."""
    chunks: list[str] = []
    for p in paths:
        p = Path(p)
        try:
            text = read_file(p)
        except Exception as exc:  # noqa: BLE001 - surface a readable note, keep going
            chunks.append(f"--- {p.name} (could not read: {exc}) ---")
            continue
        chunks.append(f"--- {p.name} ---\n{text.strip()}")
    return "\n\n".join(chunks).strip()
