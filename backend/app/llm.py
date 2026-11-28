"""OpenRouter client (chat + embeddings) using only the standard library,
plus offline fallbacks so the app runs in demo mode without a key."""
import hashlib
import json
import re
import urllib.error
import urllib.request

import numpy as np

from . import config


def _post(path: str, payload: dict, timeout: int = 60) -> dict:
    req = urllib.request.Request(
        f"{config.OPENROUTER_BASE}{path}",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {config.OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": config.APP_URL,
            "X-Title": "AI Resume Analyzer",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"OpenRouter {e.code}: {e.read().decode(errors='ignore')[:300]}") from None


# ---------------- chat ----------------
def chat(system: str, user: str, max_tokens: int = 1200, temperature: float = 0.3, json_mode: bool = False) -> str:
    payload = {
        "model": config.LLM_MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    try:
        data = _post("/chat/completions", payload)
    except RuntimeError as e:
        if json_mode and "400" in str(e):  # model doesn't support response_format
            payload.pop("response_format")
            data = _post("/chat/completions", payload)
        else:
            raise
    return (data["choices"][0]["message"]["content"] or "").strip()


def chat_json(system: str, user: str, max_tokens: int = 1500) -> dict:
    text = chat(system, user, max_tokens=max_tokens, json_mode=True)
    m = re.search(r"\{[\s\S]*\}", text)
    if not m:
        raise RuntimeError("Model did not return JSON")
    return json.loads(m.group(0))


# ---------------- embeddings ----------------
_DIM = 1024
_STOP = set("a an the and or of to in for on with at by from as is are be this that it its we you your our "
            "will can should must have has able strong good experience knowledge using use".split())


def _stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > 4 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def _demo_embed(text: str) -> np.ndarray:
    """Offline hashing embedding (word unigrams + bigrams). Only for demo mode."""
    words = [_stem(w) for w in re.findall(r"[a-z0-9+#.]+", text.lower()) if w not in _STOP]
    feats = words + [f"{a}_{b}" for a, b in zip(words, words[1:])]
    v = np.zeros(_DIM, dtype=np.float32)
    for f in feats:
        h = int(hashlib.md5(f.encode()).hexdigest(), 16)
        v[h % _DIM] += 1.0 if (h >> 20) & 1 else -1.0
    n = np.linalg.norm(v)
    return v / n if n else v


def embed(texts: list[str]) -> np.ndarray:
    """Return an (n, d) array of L2-normalised embeddings."""
    if not texts:
        return np.zeros((0, _DIM), dtype=np.float32)
    if config.DEMO_MODE:
        return np.stack([_demo_embed(t) for t in texts])
    vectors = []
    for i in range(0, len(texts), 96):
        batch = [t[:2000] for t in texts[i : i + 96]]
        data = _post("/embeddings", {"model": config.EMBED_MODEL, "input": batch})
        rows = sorted(data["data"], key=lambda d: d.get("index", 0))
        vectors.extend(r["embedding"] for r in rows)
    arr = np.asarray(vectors, dtype=np.float32)
    return arr / np.clip(np.linalg.norm(arr, axis=1, keepdims=True), 1e-9, None)
