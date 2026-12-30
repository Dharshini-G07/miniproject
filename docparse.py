"""Document analysis: read file -> pages -> clauses with traceable references,
and policy text -> sections."""
import re

NUM_CLAUSE = re.compile(r"^\s*(\(?[a-z]\)|\d+(\.\d+)+[.)]?)\s+\S")      # 2.1 text / (a) text
NUM_HEAD = re.compile(r"^\s*(\d+[.)]|section\s+\d+|article\s+\d+)\s+\S", re.I)


def read_pages(path, ext):
    if ext == ".txt":
        text = open(path, encoding="utf-8", errors="ignore").read()
        return text.split("\f")
    if ext == ".pdf":
        from pypdf import PdfReader
        return [(p.extract_text() or "") for p in PdfReader(path).pages]
    if ext == ".docx":
        from docx import Document
        doc = Document(path)
        parts = [p.text for p in doc.paragraphs]
        for t in doc.tables:                       # tables analysed separately -> appended
            for row in t.rows:
                parts.append(" | ".join(c.text for c in row.cells))
        return ["\n".join(parts)]
    raise ValueError("Unsupported file type")


def _is_heading(line):
    s = line.strip()
    if not s or len(s.split()) > 8 or s.endswith((".", ";", ",")) and not NUM_HEAD.match(s):
        return False
    if NUM_CLAUSE.match(s):
        return False
    return bool(NUM_HEAD.match(s)) or s.isupper()


def split_clauses(pages, filename):
    """Return list of dicts: {no, text, ref}. ref = file | page | section."""
    clauses, section, buf, buf_page = [], "(no heading)", [], 1

    def flush():
        nonlocal buf
        text = " ".join(" ".join(buf).split())
        if len(text) >= 30:
            clauses.append({"no": len(clauses) + 1, "text": text,
                            "ref": f"{filename} | p.{buf_page} | {section}"})
        buf = []

    seen = {}
    for pno, page in enumerate(pages, 1):
        lines = [l for l in page.splitlines()]
        # drop repeated headers/footers (same short line on >=3 pages)
        for l in set(x.strip() for x in lines if 0 < len(x.strip()) < 60):
            seen[l] = seen.get(l, 0) + 1
        for line in lines:
            s = line.strip()
            if seen.get(s, 0) >= 3 and len(pages) >= 3:
                continue
            if not s:
                flush(); continue
            if _is_heading(s):
                flush(); section = s; continue
            if NUM_CLAUSE.match(s):
                flush(); buf_page = pno
            if not buf:
                buf_page = pno
            buf.append(s)
        flush()
    return clauses


def split_policy_sections(text):
    """Policy text -> [(heading, body)] using numbered / UPPERCASE headings."""
    sections, head, body = [], None, []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if _is_heading(s):
            if head and body:
                sections.append((head, "\n".join(body)))
            head, body = s, []
        else:
            body.append(s)
    if head and body:
        sections.append((head, "\n".join(body)))
    if not sections and text.strip():             # fallback: paragraphs
        for i, para in enumerate(re.split(r"\n\s*\n", text.strip()), 1):
            sections.append((f"Paragraph {i}", para.strip()))
    return sections
