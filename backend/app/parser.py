"""Extract text from PDF/DOCX/TXT resumes and split it into labelled chunks."""
import io
import re
from dataclasses import dataclass, field

SECTION_ALIASES = {
    "summary": ["summary", "profile", "objective", "career objective", "about me", "professional summary"],
    "education": ["education", "academic", "academics", "qualification", "qualifications", "academic details"],
    "experience": ["experience", "work experience", "professional experience", "internship", "internships",
                   "employment", "work history"],
    "projects": ["projects", "academic projects", "personal projects", "key projects", "project"],
    "skills": ["skills", "technical skills", "key skills", "core competencies", "technologies", "tech stack",
               "tools", "skill set"],
    "certifications": ["certifications", "certificates", "courses", "certification", "licenses"],
    "achievements": ["achievements", "awards", "honors", "accomplishments", "hackathons"],
    "activities": ["activities", "extracurricular", "extra-curricular", "leadership", "volunteering",
                   "positions of responsibility", "co-curricular"],
}
_ALIAS_TO_SECTION = {a: s for s, aliases in SECTION_ALIASES.items() for a in aliases}

BULLET_RE = re.compile(r"^\s*(?:[•\-\*▪●◦–·➢➤►✓✔]|\d+[.)])\s+")


@dataclass
class Chunk:
    id: int
    section: str
    text: str
    kind: str = "line"  # "bullet" | "title" | "line"


@dataclass
class ParsedResume:
    text: str
    chunks: list[Chunk] = field(default_factory=list)
    sections_found: list[str] = field(default_factory=list)


def extract_text(data: bytes, filename: str) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    if name.endswith(".docx"):
        import docx
        d = docx.Document(io.BytesIO(data))
        lines = [p.text for p in d.paragraphs]
        for table in d.tables:  # many resume templates put content in tables
            for row in table.rows:
                for cell in row.cells:
                    lines.append(cell.text)
        return "\n".join(lines)
    if name.endswith(".txt"):
        return data.decode("utf-8", errors="ignore")
    raise ValueError("Unsupported file type. Upload a PDF, DOCX or TXT resume.")


def _heading(line: str) -> str | None:
    clean = re.sub(r"[^a-z\s&\-]", "", line.lower()).strip()
    if not clean or len(line.strip()) > 40:
        return None
    clean = re.sub(r"\s+", " ", clean)
    if clean in _ALIAS_TO_SECTION:
        return _ALIAS_TO_SECTION[clean]
    for alias, section in _ALIAS_TO_SECTION.items():  # "TECHNICAL SKILLS & TOOLS"
        if clean.startswith(alias) and len(clean) <= len(alias) + 12:
            return section
    return None


def parse_resume(text: str) -> ParsedResume:
    text = text.replace("\r", "")
    lines = [re.sub(r"\s+", " ", l).strip() for l in text.split("\n")]
    section = "header"
    found: list[str] = []
    blocks: list[tuple[str, str, str]] = []  # (section, text, kind)
    current = ""
    kind = "line"

    def flush():
        nonlocal current
        if current.strip():
            t = current.strip()
            k = kind
            # "Project Name | Tech, Stack" or "Company - Role, 2024" style headers
            if k != "bullet" and len(t) < 110 and ("|" in t or re.search(r"\b(19|20)\d{2}\b", t)) and not t.endswith("."):
                k = "title"
            blocks.append((section, t, k))
        current = ""

    for line in lines:
        if not line:
            flush()
            continue
        h = _heading(line)
        if h:
            flush()
            section = h
            if h not in found:
                found.append(h)
            continue
        is_bullet = bool(BULLET_RE.match(line))
        starts_new = (
            is_bullet
            or not current
            or section == "skills"  # each skills line stands alone
            or (current.endswith((".", ":")) and line[:1].isupper())
            or len(current) > 350
        )
        if starts_new:
            flush()
            kind = "bullet" if is_bullet else "line"
            current = BULLET_RE.sub("", line)
        else:
            current += " " + line  # PDF line-wrap continuation
    flush()

    chunks = []
    for sec, t, k in blocks:
        if len(t) < 12 and sec != "skills":
            continue
        chunks.append(Chunk(id=len(chunks), section=sec, text=t, kind=k))
    return ParsedResume(text=text, chunks=chunks, sections_found=found)


def split_job_description(jd: str) -> list[str]:
    """Fallback requirement extraction (demo mode): bullets / sentences of the JD."""
    parts = []
    lines = [l for l in jd.replace("\r", "").split("\n") if l.strip()]
    if lines and len(lines[0]) < 80 and not lines[0].rstrip().endswith("."):
        lines = lines[1:]  # first short line is the job title
    for line in lines:
        line = BULLET_RE.sub("", line.strip())
        if not line:
            continue
        for s in re.split(r"(?<=[.;])\s+", line):
            s = s.strip(" .;")
            if 15 <= len(s) <= 300:
                parts.append(s)
    return parts
