"""Rule-based checks for how well an ATS (and a recruiter skimming in 7 seconds) can read the resume."""
import re

from .parser import ParsedResume

ACTION_VERBS = set("""achieved analysed analyzed architected automated built collaborated conducted configured created
deployed designed developed devised drove engineered enhanced established executed generated grew implemented improved
increased integrated launched led managed mentored migrated optimised optimized organised organized orchestrated
pioneered presented programmed published reduced refactored researched resolved scaled secured shipped simplified
spearheaded streamlined tested trained transformed won wrote coordinated delivered applied modelled modeled
prototyped visualised visualized authored contributed accelerated boosted cut saved""".split())

WEAK_PHRASES = ["responsible for", "worked on", "helped with", "helped in", "involved in", "various", "etc",
                "duties included", "tasked with", "participated in"]


def _bullets(resume: ParsedResume):
    return [c.text for c in resume.chunks
            if c.section in ("experience", "projects", "achievements", "activities") and c.kind != "title"]


def run_checks(resume: ParsedResume, filename: str) -> tuple[list[dict], dict]:
    text = resume.text
    low = text.lower()
    words = len(re.findall(r"\w+", text))
    bullets = _bullets(resume)
    quantified = [b for b in bullets if re.search(r"\d", b)]
    strong = [b for b in bullets if b.split()[0].lower().strip(",.") in ACTION_VERBS] if bullets else []
    weak_hits = sorted({p for p in WEAK_PHRASES if p in low})
    pronouns = len(re.findall(r"\b(I|me|my)\b", " ".join(bullets)))
    secs = set(resume.sections_found)

    checks = []

    def add(cid, label, ok, warn, detail, weight=1.0):
        checks.append({"id": cid, "label": label, "status": "pass" if ok else ("warn" if warn else "fail"),
                       "detail": detail, "weight": weight})

    has_email = bool(re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text))
    has_phone = bool(re.search(r"(\+?\d[\d\s-]{8,}\d)", text))
    add("contact", "Email and phone number", has_email and has_phone, has_email or has_phone,
        "Found both." if has_email and has_phone else "Add a professional email and a phone number at the top.", 1.5)

    links = [n for n, p in (("LinkedIn", "linkedin"), ("GitHub", "github")) if p in low]
    add("links", "LinkedIn / GitHub links", len(links) == 2, len(links) == 1,
        f"Found: {', '.join(links)}." if links else "Add LinkedIn and GitHub URLs; recruiters check them for freshers.")

    core = {"education", "skills"}
    has_work = bool(secs & {"experience", "projects"})
    missing = [s.title() for s in core - secs] + ([] if has_work else ["Experience/Projects"])
    add("sections", "Standard section headings", not missing, len(missing) == 1,
        "Education, Skills and Experience/Projects found." if not missing
        else f"Missing or unrecognised: {', '.join(missing)}. Use standard headings so the ATS can find them.", 2)

    add("length", "Length", 250 <= words <= 900, 150 <= words <= 1200,
        f"{words} words. " + ("Good length." if 250 <= words <= 900 else
                              "Too short: add projects and impact." if words < 250 else
                              "Too long: freshers should aim for one page."))

    q_pct = round(100 * len(quantified) / len(bullets)) if bullets else 0
    add("quantified", "Quantified achievements", q_pct >= 40, q_pct >= 20,
        f"{q_pct}% of bullets contain numbers. Aim for 40%+ (e.g. 'improved accuracy to 92%', 'served 200 users').", 1.5)

    v_pct = round(100 * len(strong) / len(bullets)) if bullets else 0
    add("verbs", "Strong action verbs", v_pct >= 60, v_pct >= 30,
        f"{v_pct}% of bullets start with an action verb like Developed, Built, Optimised, Led.", 1.2)

    add("weak", "Avoids weak phrases", not weak_hits, len(weak_hits) <= 1,
        "None found." if not weak_hits else f"Replace: {', '.join(repr(w) for w in weak_hits)}.")

    add("pronouns", "No first-person pronouns in bullets", pronouns == 0, pronouns <= 2,
        "Good." if pronouns == 0 else f"{pronouns} uses of I/me/my. Start bullets with a verb instead.", 0.5)

    readable = len(text.strip()) > 300
    add("readable", "Text is machine-readable", readable, False,
        "Text extracted cleanly." if readable else "Very little text could be read. If this is a scanned/image PDF, an ATS can't read it.", 2)

    add("format", "ATS-friendly file type", filename.lower().endswith((".pdf", ".docx")), False,
        "PDF/DOCX accepted by most ATS." if filename.lower().endswith((".pdf", ".docx")) else "Submit as PDF or DOCX.", 0.5)

    pts = {"pass": 1.0, "warn": 0.5, "fail": 0.0}
    score = round(100 * sum(pts[c["status"]] * c["weight"] for c in checks) / sum(c["weight"] for c in checks))
    stats = {"words": words, "bullets": len(bullets), "quantifiedPct": q_pct, "actionVerbPct": v_pct,
             "sections": resume.sections_found}
    return checks, {"score": score, **stats}


def weak_bullets(resume: ParsedResume, n: int = 5) -> list[str]:
    """Bullets most worth rewriting: no numbers, weak openers, very short."""
    scored = []
    for b in [c.text for c in resume.chunks if c.section in ("experience", "projects") and c.kind != "title"]:
        s = 0
        s += 2 if not re.search(r"\d", b) else 0
        s += 2 if any(b.lower().startswith(p) for p in WEAK_PHRASES) else 0
        s += 1 if b.split()[0].lower().strip(",.") not in ACTION_VERBS else 0
        s += 1 if len(b) < 70 else 0
        if s and len(b) > 20:
            scored.append((s, b))
    scored.sort(key=lambda x: -x[0])
    return [b for _, b in scored[:n]]
