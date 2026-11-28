"""The RAG pipeline.

1. Parse the resume into labelled chunks (bullets / lines per section).
2. Embed the chunks and store them in a vector database (ChromaDB).
3. Extract structured requirements from the job description (LLM).
4. For every requirement, RETRIEVE the most similar resume chunks and decide
   matched / partial / missing from semantic similarity + keyword evidence.
5. Feed requirements + retrieved evidence to the LLM to GENERATE grounded
   feedback: missing skills, bullet rewrites, tailored summary.
6. Keep the vector store for follow-up "ask about my resume" questions.
"""
import logging
import re
import time
import uuid
from collections import OrderedDict

import numpy as np

from . import config, llm, prompts
from .ats_checks import ACTION_VERBS, run_checks, weak_bullets
from .parser import extract_text, parse_resume, split_job_description
from .skills import canonical, find_skills, has_term
from .vectorstore import new_store

log = logging.getLogger("analyzer")
_sessions: "OrderedDict[str, dict]" = OrderedDict()


# ---------------- step 3: requirements ----------------
def extract_requirements(jd: str) -> tuple[str, list[dict]]:
    if not config.DEMO_MODE:
        try:
            data = llm.chat_json(prompts.REQUIREMENTS_SYSTEM, f"Job description:\n{jd[:8000]}")
            reqs = []
            for r in data.get("requirements", [])[:12]:
                text = str(r.get("text", "")).strip()
                if not text:
                    continue
                reqs.append({
                    "text": text,
                    "category": r.get("category", "other"),
                    "importance": "must" if r.get("importance") == "must" else "nice",
                    "keywords": [canonical(str(k)) for k in (r.get("keywords") or [])][:4],
                })
            if reqs:
                return str(data.get("role") or "this role"), reqs
        except Exception as e:  # fall back to heuristics rather than failing the analysis
            log.warning("Requirement extraction failed: %s", e)

    reqs = []
    for s in split_job_description(jd)[:12]:
        low = s.lower()
        if any(w in low for w in ("benefit", "equal opportunity", "we offer", "about us", "apply")):
            continue
        reqs.append({
            "text": s,
            "category": "skill" if find_skills(s) else "other",
            "importance": "nice" if any(w in low for w in ("prefer", "plus", "bonus", "nice to have", "good to have")) else "must",
            "keywords": sorted(find_skills(s))[:4],
        })
    first = jd.strip().split("\n")[0][:60]
    return (first if len(first) < 60 else "this role"), reqs


# ---------------- step 4: retrieval + matching ----------------
def _is_alternatives(text: str) -> bool:
    return bool(re.search(r"\b(or|such as|like|e\.g\.|any of|one of)\b", text, re.I))



def match_requirements(reqs, store, resume_text):
    if not reqs:
        return []
    req_vecs = llm.embed([r["text"] for r in reqs])
    lo = config.SIM_PARTIAL - 0.08
    out = []
    for r, vec in zip(reqs, req_vecs):
        hits = store.query(vec, config.TOP_K)
        best = hits[0]["score"] if hits else 0.0
        sem = float(np.clip((best - lo) / (config.SIM_MATCH - lo), 0, 1))
        found = [k for k in r["keywords"] if has_term(resume_text, k)]
        missing = [k for k in r["keywords"] if k not in found]
        if r["keywords"] and found and _is_alternatives(r["text"]):
            kw, missing = 1.0, []  # "FastAPI, Flask or Django": any one is enough
        else:
            kw = len(found) / len(r["keywords"]) if r["keywords"] else None
        score = sem if kw is None else max(sem, 0.6 * kw + 0.4 * sem)
        status = "matched" if score >= 0.72 else "partial" if score >= 0.4 else "missing"
        out.append({
            **r,
            "status": status,
            "score": round(score * 100),
            "similarity": round(best, 3),
            "keywordsFound": found,
            "keywordsMissing": missing,
            "evidence": [{"text": h["text"], "section": h["meta"].get("section", ""), "score": round(h["score"], 3)}
                         for h in hits if h["score"] >= config.SIM_PARTIAL - 0.05][:2],
        })
    return out


def skill_gap(jd: str, reqs: list[dict], resume_text: str):
    must = {k for r in reqs if r["importance"] == "must" for k in r["keywords"]}
    jd_skills = find_skills(jd) | {k for r in reqs for k in r["keywords"]}
    # Alternatives already satisfied by another option aren't real gaps
    covered = {k for r in reqs if _is_alternatives(r["text"]) and any(has_term(resume_text, x) for x in r["keywords"])
               for k in r["keywords"] if not has_term(resume_text, k)}
    jd_skills -= covered
    matched = sorted(s for s in jd_skills if has_term(resume_text, s))
    missing = sorted((s for s in jd_skills if s not in matched), key=lambda s: (s not in must, s))
    extra = sorted(find_skills(resume_text) - set(jd_skills))
    if jd_skills:
        w = {s: 2 if s in must else 1 for s in jd_skills}
        score = round(100 * sum(w[s] for s in matched) / sum(w.values()))
    else:
        score = 0
    return score, {
        "matched": matched,
        "missing": [{"skill": s, "important": s in must} for s in missing],
        "extra": extra,
    }


# ---------------- step 5: generation ----------------
def _demo_feedback(role, results, skills, bullets):
    missing = [m["skill"] for m in skills["missing"]][:4]
    verbs = ["Developed", "Built", "Implemented", "Optimised", "Designed"]
    rewrites = []
    for i, b in enumerate(bullets):
        body = b.rstrip(".")
        for p in ("Responsible for ", "Worked on ", "Helped with ", "Helped in ", "Involved in "):
            if body.lower().startswith(p.lower()):
                body = body[len(p):]
        first = body.split()[0].lower() if body else ""
        if first in ACTION_VERBS:
            improved = f"{body}, achieving [X% improvement / N users]."
        else:
            improved = f"{verbs[i % len(verbs)]} {body[0].lower() + body[1:]}, achieving [X% improvement / N users]."
        rewrites.append({"original": b, "improved": improved,
                         "why": "Starts with an action verb and adds measurable impact (fill in the real number)."})
    matched = [r for r in results if r["status"] == "matched"]
    return {
        "summary": f"Demo-mode feedback (no OpenRouter key). The resume matches {len(matched)} of {len(results)} "
                   f"requirements for {role}. Add an OPENROUTER_API_KEY for detailed AI feedback.",
        "strengths": [f"Shows evidence for: {r['text'][:80]}" for r in matched[:3]],
        "missingSkills": [{"skill": s, "why": "Mentioned in the job description.",
                           "howToAdd": f"Build a small project using {s} and list it under Projects."} for s in missing],
        "bulletRewrites": rewrites,
        "tailoredSummary": "",
        "keywordsToAdd": missing,
    }


def generate_feedback(role, results, skills, bullets):
    if config.DEMO_MODE:
        return _demo_feedback(role, results, skills, bullets)
    lines = []
    for i, r in enumerate(results, 1):
        ev = " | ".join(e["text"][:200] for e in r["evidence"]) or "(no relevant evidence found)"
        lines.append(f"{i}. [{r['importance'].upper()}] {r['text']} -> {r['status'].upper()} ({r['score']}%). Evidence: {ev}")
    user = "\n".join([
        f"Target role: {role}",
        "",
        "Requirement match (retrieved from the resume):",
        *lines,
        "",
        f"Job keywords present in resume: {', '.join(skills['matched']) or 'none'}",
        f"Job keywords missing: {', '.join(m['skill'] for m in skills['missing']) or 'none'}",
        "",
        "Weakest resume bullets to rewrite:",
        *[f"- {b}" for b in bullets],
    ])
    data = llm.chat_json(prompts.FEEDBACK_SYSTEM, user, max_tokens=1800)

    def lst(key, n):
        v = data.get(key) or []
        return v[:n] if isinstance(v, list) else []

    return {
        "summary": str(data.get("summary", "")),
        "strengths": [str(s) for s in lst("strengths", 4)],
        "missingSkills": [m for m in lst("missingSkills", 4) if isinstance(m, dict) and m.get("skill")],
        "bulletRewrites": [b for b in lst("bulletRewrites", 6) if isinstance(b, dict) and b.get("improved")],
        "tailoredSummary": str(data.get("tailoredSummary", "")),
        "keywordsToAdd": [str(k) for k in lst("keywordsToAdd", 10)],
    }


def verdict(score: int) -> str:
    return ("Excellent match" if score >= 80 else "Good match" if score >= 65 else
            "Fair match: tailor it more" if score >= 50 else "Weak match: significant gaps")


# ---------------- orchestration ----------------
def analyze(file_bytes: bytes, filename: str, jd: str) -> dict:
    t0 = time.time()
    text = extract_text(file_bytes, filename)
    if len(text.strip()) < 100:
        raise ValueError("Could not read text from this file. If it is a scanned image PDF, export it as a text PDF or DOCX.")
    if len(jd.strip()) < 50:
        raise ValueError("Paste the full job description (at least a few lines).")

    resume = parse_resume(text)
    store = new_store()
    chunks = resume.chunks
    store.add(llm.embed([c.text for c in chunks]), [c.text for c in chunks],
              [{"section": c.section, "chunk": c.id} for c in chunks])

    role, reqs = extract_requirements(jd)
    results = match_requirements(reqs, store, resume.text)
    kw_score, skills = skill_gap(jd, reqs, resume.text)
    checks, ats = run_checks(resume, filename)

    weights = [2 if r["importance"] == "must" else 1 for r in results]
    sem_score = round(sum(r["score"] * w for r, w in zip(results, weights)) / sum(weights)) if results else 0
    overall = round(0.45 * sem_score + 0.35 * kw_score + 0.20 * ats["score"])

    feedback, feedback_error = None, None
    try:
        feedback = generate_feedback(role, results, skills, weak_bullets(resume))
    except Exception as e:
        log.warning("Feedback generation failed: %s", e)
        feedback_error = str(e)

    sid = uuid.uuid4().hex
    _sessions[sid] = {"store": store, "jd": jd, "role": role}
    while len(_sessions) > config.MAX_SESSIONS:
        _, old = _sessions.popitem(last=False)
        old["store"].delete()

    return {
        "id": sid,
        "demo": config.DEMO_MODE,
        "vectorBackend": store.backend,
        "role": role,
        "overall": overall,
        "verdict": verdict(overall),
        "scores": {"semantic": sem_score, "keyword": kw_score, "ats": ats["score"]},
        "requirements": results,
        "skills": skills,
        "atsChecks": checks,
        "stats": {k: v for k, v in ats.items() if k != "score"} | {"chunks": len(chunks)},
        "feedback": feedback,
        "feedbackError": feedback_error,
        "elapsedMs": round((time.time() - t0) * 1000),
    }


def ask(session_id: str, question: str) -> dict:
    s = _sessions.get(session_id)
    if not s:
        raise KeyError("Session expired. Analyse the resume again.")
    hits = s["store"].query(llm.embed([question])[0], 4)
    sources = [{"n": i + 1, "text": h["text"], "section": h["meta"].get("section", ""), "score": round(h["score"], 3)}
               for i, h in enumerate(hits)]
    if config.DEMO_MODE:
        answer = "Demo mode: here are the most relevant parts of your resume. Add an OpenRouter key for AI answers."
    else:
        excerpts = "\n".join(f"[{x['n']}] ({x['section']}) {x['text']}" for x in sources)
        answer = llm.chat(prompts.ASK_SYSTEM,
                          f"Job description:\n{s['jd'][:3000]}\n\nResume excerpts:\n{excerpts}\n\nQuestion: {question}",
                          max_tokens=400)
    return {"answer": answer, "sources": sources}
