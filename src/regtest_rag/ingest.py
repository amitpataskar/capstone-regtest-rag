"""
Ingestion stage: parse -> cleanse -> semantic overlapping chunk.

Turns raw, messy source documents (PDF / HTML / XML / Markdown) into clean, overlapping
text chunks tagged with their source label and layer, ready to embed and index.
"""
from __future__ import annotations
import re
from pathlib import Path
from typing import List, Tuple
from .schemas import SourceChunk

DOC_EXTS = {".pdf", ".html", ".htm", ".xml", ".md", ".txt"}
# provenance/meta files we never index as knowledge
SKIP_NAMES = {"readme.md", "manifest.md", "licences.md", "licenses.md"}


# ------------------------------------------------------------------ parsing
def parse_document(path: Path) -> str:
    """Extract raw text from a document, routing by file type."""
    ext = path.suffix.lower()
    if ext == ".pdf":
        import fitz  # PyMuPDF
        with fitz.open(path) as doc:
            return "\n".join(page.get_text("text") for page in doc)
    if ext in {".html", ".htm"}:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "lxml")
        for tag in soup(["script", "style", "nav", "header", "footer"]):
            tag.decompose()                       # drop boilerplate before extracting text
        return soup.get_text("\n")
    if ext == ".xml":
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "xml")
        return soup.get_text("\n")
    return path.read_text(encoding="utf-8", errors="ignore")   # .md / .txt


# ------------------------------------------------------------------ cleansing
def clean_text(raw: str) -> str:
    """Structural cleansing: fix PDF artefacts and normalise whitespace while keeping
    paragraph boundaries (those boundaries are what semantic chunking relies on)."""
    t = raw.replace("\x0c", "\n")                 # form-feed -> newline
    t = re.sub(r"-\n(\w)", r"\1", t)              # join words hyphenated across line breaks
    t = re.sub(r"[ \t]+", " ", t)                 # collapse runs of spaces/tabs
    t = re.sub(r" *\n *", "\n", t)                # trim spaces around newlines
    t = re.sub(r"\n{3,}", "\n\n", t)              # collapse blank-line runs to one blank line
    return t.strip()


# ------------------------------------------------------------------ structural splitting
def _looks_like_heading(line: str) -> bool:
    s = line.strip()
    if not s:
        return False
    if s.startswith("#"):                          # markdown heading
        return True
    if re.match(r"^(§|Sec\.|Part|PART|Subpart|Appendix)\b", s):   # regulation section markers
        return True
    # short, title-ish line: capitalised, few words, no trailing period
    if len(s) <= 70 and not s.endswith(".") and len(s.split()) <= 10 and s[0:1].isupper():
        return True
    return False


def split_blocks(text: str) -> List[Tuple[str, str]]:
    """Split into (section, paragraph) pairs, carrying the nearest preceding heading.
    Paragraphs are separated by blank lines; this preserves *meaning units* so we never
    cut a sentence in half (the core idea behind SEMANTIC chunking)."""
    blocks: List[Tuple[str, str]] = []
    section = ""
    buf: List[str] = []

    def flush():
        nonlocal buf
        if buf:
            para = "\n".join(buf).strip()
            if para:
                blocks.append((section, para))
            buf = []

    for line in text.split("\n"):
        if _looks_like_heading(line):
            flush()
            section = line.strip().lstrip("#").strip()
            continue
        if line.strip() == "":
            flush()
        else:
            buf.append(line)
    flush()
    return blocks


# ------------------------------------------------------------------ chunking (semantic + overlapping)
def _overlap_tail(text: str, overlap_chars: int) -> str:
    """Return the last ~overlap_chars of text, starting at a word boundary."""
    if overlap_chars <= 0:
        return ""
    if len(text) <= overlap_chars:
        return text
    tail = text[-overlap_chars:]
    sp = tail.find(" ")
    return tail[sp + 1:] if 0 <= sp < len(tail) - 1 else tail


def chunk_text(text: str, source: str, track: str, doc_path, max_chars: int,
               overlap_chars: int) -> List[SourceChunk]:
    """Pack whole paragraphs into chunks up to max_chars, and prepend an OVERLAP tail of
    the previous chunk to each new chunk so context that straddles a boundary is not lost."""
    blocks = split_blocks(clean_text(text))
    chunks: List[SourceChunk] = []
    buf, buf_section, idx = "", "", 0

    def emit(content: str, section: str):
        nonlocal idx
        body = content.strip()
        if body:
            chunks.append(SourceChunk(chunk_id=f"{doc_path}::{idx}", source=source, track=track,
                                      doc_path=str(doc_path), text=body,
                                      metadata={"section": section}))
            idx += 1

    # v2 chunking: NEVER pack across a section boundary once the current chunk has substance.
    # Rationale (tuning log 2026-06-28): v1 packed the Returns table and the NOC section of one
    # KB doc into a single chunk; the table dominated the embedding and the NOC content became
    # unfindable (recall failure). Breaking at headings keeps each chunk on one topic. The
    # MIN_SECTION_BREAK guard stops tiny fragments (stray sub-headings) from over-fragmenting.
    MIN_SECTION_BREAK = 400

    for section, para in blocks:
        if not buf:
            buf, buf_section = para, section
            continue
        section_changed = section != buf_section and len(buf) >= MIN_SECTION_BREAK
        if not section_changed and len(buf) + 1 + len(para) <= max_chars:
            buf += "\n" + para                     # same topic, fits -> keep accumulating
        else:
            emit(buf, buf_section)                  # topic change or chunk full -> emit
            carry = "" if section_changed else _overlap_tail(buf, overlap_chars)
            buf = (carry + "\n" + para).strip() if carry else para
            buf_section = section
            while len(buf) > max_chars:             # a single huge paragraph -> hard-split with overlap
                emit(buf[:max_chars], buf_section)
                buf = _overlap_tail(buf[:max_chars], overlap_chars) + buf[max_chars:]
    emit(buf, buf_section)
    return chunks


# ------------------------------------------------------------------ discovery + orchestration
def source_label(path: Path, source_name: str) -> str:
    """Human-readable, citeable source label used in every chunk and every citation."""
    stem, parent = path.stem, path.parent.name
    if source_name == "engagement":
        return f"engagement: {stem}"
    if "part1005" in stem: return "eCFR 12 CFR Part 1005 (Reg E)"
    if "part229" in stem:  return "eCFR 12 CFR Part 229 (Reg CC)"
    if "part210" in stem:  return "eCFR 12 CFR Part 210 (Reg J)"
    if "part1030" in stem: return "eCFR 12 CFR Part 1030 (Reg DD)"
    if parent == "cfpb":             return f"CFPB Reg E ({stem})"
    if parent == "fed_reserve":      return "Fed Operating Circular 4 (ACH)"
    if parent == "federal_register": return f"Federal Register {stem}"
    return f"{source_name}: {stem}"


def discover_files(root: Path) -> List[Path]:
    """All indexable docs under root, excluding control files (leading '_') and meta files."""
    out = []
    for p in sorted(Path(root).rglob("*")):
        if not p.is_file() or p.suffix.lower() not in DOC_EXTS:
            continue
        if p.name.startswith("_"):                 # e.g. _seeded_issues.md (eval ground truth)
            continue
        if p.name.lower() in SKIP_NAMES:           # README / MANIFEST / LICENCES
            continue
        out.append(p)
    return out


def build_source_chunks(source_name: str, root, track: str, chunk_cfg: dict) -> List[SourceChunk]:
    chunks: List[SourceChunk] = []
    for path in discover_files(Path(root)):
        raw = parse_document(path)
        chunks.extend(chunk_text(raw, source_label(path, source_name), track, path,
                                 chunk_cfg["max_chars"], chunk_cfg["overlap_chars"]))
    return chunks
