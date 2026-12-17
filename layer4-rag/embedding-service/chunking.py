"""Split the Keystone Living policy documents into retrieval chunks.

Each "## " section becomes a chunk. Long sections are split on "### "
sub-headings, then on blank lines, so every chunk stays well under the
512-token limit of the embedding model. The document title and section
heading are prepended to the chunk text so a chunk carries its own context.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

MAX_CHARS = 1400
NAMESPACE = uuid.UUID("6f1c8c1e-5d0b-4c39-9a51-7b1f3c2a9e10")


@dataclass
class Chunk:
    id: str
    doc_id: str
    title: str
    section: str
    text: str

    def to_dict(self) -> dict:
        return asdict(self)


def _split_long(body: str, max_chars: int) -> list[str]:
    if len(body) <= max_chars:
        return [body]
    parts: list[str] = []
    blocks = re.split(r"(?m)^(?=### )", body) if "### " in body else re.split(r"\n\s*\n", body)
    current = ""
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        if current and len(current) + len(block) + 2 > max_chars:
            parts.append(current)
            current = block
        else:
            current = f"{current}\n\n{block}" if current else block
        while len(current) > max_chars:  # a single oversized block: hard split on lines
            cut = current.rfind("\n", 0, max_chars)
            cut = cut if cut > max_chars // 2 else max_chars
            parts.append(current[:cut].strip())
            current = current[cut:].strip()
    if current:
        parts.append(current)
    return parts


def chunk_markdown(doc_id: str, markdown: str, max_chars: int = MAX_CHARS) -> list[Chunk]:
    lines = markdown.strip().splitlines()
    title = doc_id.replace("_", " ").title()
    if lines and lines[0].startswith("# "):
        title = lines[0][2:].strip()
        lines = lines[1:]

    sections: list[tuple[str, list[str]]] = [("Overview", [])]
    for line in lines:
        if line.startswith("## "):
            sections.append((line[3:].strip(), []))
        else:
            sections[-1][1].append(line)

    chunks: list[Chunk] = []
    for heading, body_lines in sections:
        body = "\n".join(body_lines).strip()
        if len(body) < 40:  # skip empty headers and one-line separators
            continue
        for n, part in enumerate(_split_long(body, max_chars)):
            index = len(chunks)
            chunks.append(Chunk(
                id=str(uuid.uuid5(NAMESPACE, f"{doc_id}:{index}")),
                doc_id=doc_id,
                title=title,
                section=heading if n == 0 else f"{heading} (part {n + 1})",
                text=f"{title}\n{heading}\n{part}",
            ))
    return chunks


def load_documents(directory: str | Path) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in sorted(Path(directory).glob("*.md")):
        chunks.extend(chunk_markdown(path.stem, path.read_text(encoding="utf-8")))
    return chunks
