"""Long-context recall: passages of chapters before the previous one, ranked by local Ollama
EmbeddingGemma 2 when available, with an automatic stdlib TF-IDF cosine fallback so chapter 3+
never fails offline."""
from __future__ import annotations

from collections import Counter
import json
import math
import operator
from pathlib import Path
import re
import urllib.request

from . import files

MODEL, URL, DIMS, PASSAGE, BUDGET = "embeddinggemma-2:270m", "http://127.0.0.1:11434/api/embed", 256, 1200, 8_000
_WORD = re.compile(r"[a-z]{3,}")
_BRACKET = re.compile(r"^[ \t>]*\[[^\n]+\]$", re.M)
_STOP = frozenset("the and that this with from they them their there then than were when what have been into over "
                  "your will would could about which where while after before because his her him she you not but for "
                  "are was had one out all can said back down just like more some than through still only".split())


def embed(texts: list[str]) -> list[list[float]]:
    """Unit vectors from local Ollama, cut to DIMS (Matryoshka) and renormalized; nothing leaves the box."""
    request = urllib.request.Request(URL, json.dumps({"model": MODEL, "input": texts}).encode("utf-8"),
                                     {"content-type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            vectors = json.loads(response.read())["embeddings"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise ValueError(f"Recall needs {MODEL} on Ollama at {URL}: {error}") from error
    if len(vectors) != len(texts):
        raise ValueError(f"Ollama returned {len(vectors)} vectors for {len(texts)} texts")
    return [[round(x / norm, 5) for x in v[:DIMS]] for v in vectors for norm in [math.hypot(*v[:DIMS]) or 1.0]]


def passages(chapter: str) -> list[str]:
    """Paragraphs joined in order up to PASSAGE characters; a scene break always ends a passage."""
    out, current, same = [], "", False
    def flush():
        if current:
            out.append(f"{out.pop()}\n\n{current}" if same and len(current) < 250 else current)
    for paragraph in (p.strip() for p in re.split(r"\n[ \t]*\n", chapter) if p.strip()):
        if paragraph == "***":
            flush()
            current, same = "", False
        elif current and len(current) + len(paragraph) > PASSAGE:
            out.append(current)
            current, same = paragraph, True
        else:
            current = f"{current}\n\n{paragraph}".strip()
    flush()
    return out


def _prose(text: str) -> str:
    return _BRACKET.sub("", text).strip()


def _sheet_dump(text: str) -> bool:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    br = sum(bool(_BRACKET.match(ln)) for ln in lines)
    return br >= 5 and br * 2 >= len(lines)


def index(root: Path, k: int) -> list[tuple[str, list[float]]]:
    """Chapter k's passages with their vectors, embedded once per chapter text, model and cut."""
    body, cache = files.read(root / f"ch{k:02d}" / "chapter.md"), root / f"ch{k:02d}" / "vectors.json"
    stamp = {"model": MODEL, "dims": DIMS, "passage": PASSAGE, "v": 3, "chapter": files.sha(body.encode())}
    found = files.load(cache) if cache.is_file() else {}
    if {name: found.get(name) for name in stamp} != stamp:
        chunks = passages(body)
        found = stamp | {"passages": chunks, "vectors": embed([f"title: none | text: {_prose(c) or c}" for c in chunks])}
        files.save(cache, found)
    return list(zip(found["passages"], found["vectors"]))


def _tokens(text: str) -> Counter[str]:
    return Counter(w for w in _WORD.findall(_prose(text).lower()) if w not in _STOP)


def _lexical_scores(pool: list[tuple[int, int, str]], lines: list[str]) -> dict[tuple[int, int], float]:
    """Stdlib TF-IDF cosine similarity fallback when local Ollama embeddings are unavailable."""
    docs = [_tokens(text) for _, _, text in pool]
    df = Counter(w for doc in docs for w in doc)
    n_docs = len(docs) + 1
    idf = {w: math.log(n_docs / (1 + c)) + 1.0 for w, c in df.items()}
    queries = [_tokens(line) for line in lines]

    def cos(a: Counter[str], b: Counter[str]) -> float:
        num = sum(a[w] * b[w] * idf.get(w, 1.0) ** 2 for w in a.keys() & b.keys())
        if not num:
            return 0.0
        na = math.sqrt(sum((c * idf.get(w, 1.0)) ** 2 for w, c in a.items()))
        nb = math.sqrt(sum((c * idf.get(w, 1.0)) ** 2 for w, c in b.items()))
        return num / (na * nb) if na and nb else 0.0

    return {(k, i): max((cos(q, doc) for q in queries), default=0.0)
            for (k, i, _), doc in zip(pool, docs)}


def recall(root: Path, n: int, query: str, room: int) -> str:
    """For chapter n's plan: passages of chapters 1 to n-2 closest to any line of the query, best first until
    room (at most BUDGET) characters are used, then put back in story order. Before chapter 3 there are none."""
    lines = [line.strip(" \t-*") for line in query.splitlines() if not line.lstrip().startswith(("#", "["))]
    lines, room = [line for line in lines if len(line) > 12], min(room, BUDGET)
    if n < 3 or room < PASSAGE or not lines:
        return ""
    try:
        pool_v = [(k, i, text, vector) for k in range(1, n - 1)
                  for i, (text, vector) in enumerate(index(root, k)) if not _sheet_dump(text)]
        asked = embed([f"task: search result | query: {line}" for line in lines])
        score = {(k, i): max(sum(map(operator.mul, q, v)) for q in asked) for k, i, _, v in pool_v}
        pool = [(k, i, text) for k, i, text, _ in pool_v]
    except ValueError:
        pool = [(k, i, text) for k in range(1, n - 1)
                for i, text in enumerate(passages(files.read(root / f"ch{k:02d}" / "chapter.md")))
                if not _sheet_dump(text)]
        score = _lexical_scores(pool, lines)
    chosen, counts, used, cap = [], Counter(), 0, 2 if n >= 6 else 99
    for k, i, text in sorted(pool, key=lambda p: -score[p[0], p[1]]):
        entry = f"(Chapter {k})\n{text}"
        if counts[k] < cap and used + len(entry) + 7 <= room:
            chosen, used = chosen + [(k, i, entry)], used + len(entry) + 7
            counts[k] += 1
    return "\n\n***\n\n".join(entry for _, _, entry in sorted(chosen))
