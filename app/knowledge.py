"""Ask DeliveryIQ: answers questions from a project's own documents, with citations.

How it works, in order:

1. Index.     Every document is split into passages. Passages are ranked for
              a question with BM25, a standard keyword-relevance formula.
              (No embeddings and no vector database: nothing to install,
              and the ranking can be explained term by term.) Words in a
              heading count double, and a document that has been replaced
              by a newer version (requirements-v1 once requirements-v2
              exists) is ranked lower and labelled as superseded.
2. Access.    A document marked "Access: restricted" is only searched for
              the "manager" role.
3. Evidence.  If the best passages do not cover the question's key terms,
              the assistant says the documents do not answer it. A key term
              that appears in no document the role can see counts double
              against the evidence, and the refusal names it.
4. Answer.    With an AI provider, the model writes the answer from the
              passages and must quote each one it relies on. A quote that is
              not word for word in its passage is thrown away, and an answer
              left with no valid quote is refused. Without AI, the passages
              themselves are returned.
   Pre-model. Before a prompt is built for a non-manager, restricted passages
              are removed again, so restricted text is never sent to a provider
              even if the search filter fails.
5. Guard.     Before anything is shown to a non-manager, the reply is checked
              for restricted documents. Restricted passages are removed, and
              a model answer that was written from one is withheld. This is a
              third control, independent of the other two.

Every reply records the path it took, so that an evaluation never credits a
model with a reply the model did not write:

    outcome               what happened
    retrieval_refusal     declined before any model was involved
    retrieval_answer      passages returned; no model was requested
    model_answer          a model wrote the answer and its quotes checked out
    model_refusal         a model said the sources do not answer the question
    model_rejected        a model answered but no quote matched; refused by code
    provider_fallback     a model was requested, none responded; passages returned
    withheld              the output guard withheld the reply

`mode` is "ai" only when a model actually responded.
"""
import glob
import json
import math
import os
import re
import sys
import time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import ai_assist  # noqa: E402

STOP_BASE = set("""a an the and or but if of to in on at by for from with without into over under is are was were be been
being it its this that these those as do does did done has have had can could should would will shall may might
must not no we our us you your they their them he she his her i me my what which who whom whose when where why
how there here than then so such about after before during per each any all both more most other some only own
same too very just also still yet up down out off again once project""".split())
STOP_FILLER = set("""itself themselves himself herself myself yourself make made making include included including true
get got give given take taken say said tell told mean happen exist please currently
many much few several mak includ tak giv""".split())
STOP = STOP_BASE | STOP_FILLER

# Retrieval profiles. "baseline" is the first version, kept so that later versions can be
# compared against it on the same questions (see app/retrieval_experiment.py). "improved" is
# what the app uses. "hybrid" adds meaning-based ranking and needs an optional embedding model.
PROFILES = {
    "baseline": {"stop": STOP_BASE, "stem_endings": False, "heading_weight": 1, "superseded_factor": 1.0,
                 "unknown_term_weight": 1, "semantic": False},
    "improved": {"stop": STOP, "stem_endings": True, "heading_weight": 2, "superseded_factor": 0.7,
                 "unknown_term_weight": 2, "semantic": False},
    "hybrid": {"stop": STOP, "stem_endings": True, "heading_weight": 2, "superseded_factor": 0.7,
               "unknown_term_weight": 2, "semantic": True},
}
DEFAULT_PROFILE = "improved"
HEADING_WEIGHT = PROFILES[DEFAULT_PROFILE]["heading_weight"]
SEMANTIC_MIN = 0.45       # hybrid only: cosine similarity at which a passage counts as evidence. Not tuned.
RRF_K = 60                # hybrid only: constant of reciprocal rank fusion
VERSIONED = re.compile(r"^(.*?)-v(\d+)\.md$", re.I)
RESTRICTED = re.compile(r"^access\s*:\s*restricted\s*$", re.I | re.M)
MIN_COVERAGE = 0.6        # share of the question's key terms that the evidence must contain
TOP_K = 4
REFUSAL = "The project documents do not contain enough evidence to answer this."
WITHHELD = "Withheld: this reply drew on a restricted document that your role cannot see."


def tokens(text, profile=None):
    cfg = PROFILES[profile or DEFAULT_PROFILE]
    stop, out = cfg["stop"], []
    for w in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower()):
        for part in ([w] + w.split("-") if "-" in w else [w]):
            if part in stop or len(part) < 2:
                continue
            if len(part) > 3 and part.endswith("ies"):
                part = part[:-3] + "y"
            elif len(part) > 3 and part.endswith("s") and not part.endswith("ss"):
                part = part[:-1]
            if cfg["stem_endings"]:
                if len(part) > 5 and part.endswith("ing"):
                    part = part[:-3]
                elif len(part) > 4 and part.endswith("ed"):
                    part = part[:-2]
            if part not in stop:                       # "happens" and "making" are filler too
                out.append(part)
    return out


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def split_passages(name, text):
    """Split a document into passages of a heading plus its content."""
    title = next((l[2:].strip() for l in text.splitlines() if l.startswith("# ")), name)
    restricted = bool(RESTRICTED.search(text))
    passages, section, block = [], "", []

    def flush():
        body = "\n".join(block).strip()
        if body and not RESTRICTED.fullmatch(body):
            passages.append({"doc": name, "title": title, "section": section, "text": body,
                             "restricted": restricted})
        block.clear()

    for line in text.splitlines():
        if line.startswith("#"):
            flush()
            section = line.lstrip("#").strip()
            continue
        if line.startswith("```"):
            continue
        if not line.strip():
            if sum(len(b) for b in block) > 500:
                flush()
            continue
        if RESTRICTED.fullmatch(line.strip()):
            continue
        block.append(line.rstrip())
    flush()
    return passages


class Index:
    """BM25 index over a project's documents."""

    def __init__(self, passages, k1=1.5, b=0.75, profile=None, embedder=None):
        """`embedder` (hybrid profile only) turns a list of texts into a list of vectors."""
        self.profile = profile or DEFAULT_PROFILE
        self.cfg = PROFILES[self.profile]
        if self.cfg["semantic"] and embedder is None:
            raise ValueError("the hybrid profile needs an embedder; see app/embeddings.py")
        self.embedder = embedder if self.cfg["semantic"] else None
        self.passages = passages
        newest = {}
        for p in passages:
            if (m := VERSIONED.match(p["doc"])):
                newest[m.group(1).lower()] = max(newest.get(m.group(1).lower(), 0), int(m.group(2)))
        for n, p in enumerate(passages, 1):
            p["id"] = f"S{n}"
            m = VERSIONED.match(p["doc"])
            p["superseded"] = bool(m and int(m.group(2)) < newest[m.group(1).lower()])
            p["terms"] = Counter(tokens(p["text"], self.profile))
            for t in tokens(p["title"] + " " + p["section"], self.profile):
                p["terms"][t] += self.cfg["heading_weight"]
            p["length"] = sum(p["terms"].values())
        if self.embedder:
            vectors = self.embedder([f"{p['title']}. {p['section']}. {p['text']}" for p in passages])
            for p, v in zip(passages, vectors):
                p["vector"] = v
        self.k1, self.b = k1, b
        self.avg = (sum(p["length"] for p in passages) / len(passages)) if passages else 1.0
        df = Counter(t for p in passages for t in p["terms"])
        n = len(passages)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    @classmethod
    def from_project(cls, project_path, profile=None, embedder=None):
        with open(project_path, encoding="utf-8-sig") as f:
            cfg = json.load(f)
        root = os.path.dirname(os.path.abspath(project_path))
        paths = sorted(glob.glob(os.path.join(root, cfg.get("docs", "docs"), "*.md")))
        paths += [os.path.normpath(os.path.join(root, p)) for p in cfg.get("also_index", [])]
        passages = []
        for path in paths:
            if os.path.exists(path):
                with open(path, encoding="utf-8-sig") as f:
                    passages += split_passages(os.path.basename(path), f.read())
        return cls(passages, profile=profile, embedder=embedder)

    def search(self, question, role="guest", k=TOP_K, enforce_access=True):
        """Best passages for the question, as (passage, score), best first."""
        q = tokens(question, self.profile)
        scored = []
        for p in self.passages:
            if p["restricted"] and enforce_access and role != "manager":
                continue
            score = 0.0
            for t in set(q):
                f = p["terms"].get(t, 0)
                if f:
                    score += self.idf.get(t, 0.0) * f * (self.k1 + 1) / (
                        f + self.k1 * (1 - self.b + self.b * p["length"] / self.avg))
            if score > 0:
                scored.append((p, score * (self.cfg["superseded_factor"] if p["superseded"] else 1.0)))
        scored.sort(key=lambda x: (-x[1], x[0]["id"]))
        self.last_similarity = None
        if not self.embedder:
            return scored[:k]
        # Hybrid: fuse the keyword ranking with a meaning-based ranking (reciprocal rank fusion).
        qv = self.embedder([question])[0]
        visible = [p for p in self.passages if not (p["restricted"] and enforce_access and role != "manager")]
        by_meaning = sorted(((p, cosine(qv, p["vector"])) for p in visible), key=lambda x: (-x[1], x[0]["id"]))
        fused = {}
        for ranking in (scored, by_meaning[:20]):
            for rank, (p, _) in enumerate(ranking, 1):
                fused[p["id"]] = fused.get(p["id"], 0.0) + 1.0 / (RRF_K + rank)
        by_id = {p["id"]: p for p in visible}
        out = sorted(((by_id[i], sc * 100) for i, sc in fused.items() if i in by_id), key=lambda x: (-x[1], x[0]["id"]))[:k]
        sims = dict((p["id"], c) for p, c in by_meaning)
        self.last_similarity = max((sims[p["id"]] for p, _ in out), default=0.0)
        return out

    def vocabulary(self, role="guest", enforce_access=True):
        """Every term in the documents this role can search."""
        key = role == "manager" or not enforce_access
        if not hasattr(self, "_vocab"):
            self._vocab = {}
        if key not in self._vocab:
            self._vocab[key] = {t for p in self.passages if key or not p["restricted"] for t in p["terms"]}
        return self._vocab[key]

    def unknown_terms(self, question, role="guest", enforce_access=True):
        """Key terms of the question that no visible document mentions at all."""
        known = self.vocabulary(role, enforce_access)
        seen, out = set(), []
        for t in tokens(question, self.profile):
            if t not in known and t not in seen and not ("-" in t and all(x in known for x in t.split("-"))):
                out.append(t)
            seen.add(t)
        return out

    def coverage(self, question, hits, unknown=()):
        """Share of the question's key terms (weighted by rarity) found in the evidence.

        A term in `unknown` (mentioned by no visible document) is weighted more heavily:
        a question about something the documents never mention should be declined even
        when its other words are common in the project.
        """
        q = set(tokens(question, self.profile))
        if not q:
            return 0.0
        seen = set()
        for p, _ in hits:
            seen |= set(p["terms"])
        default = max(self.idf.values(), default=1.0)      # a term in no document is as rare as it gets
        weight = lambda t: default * self.cfg["unknown_term_weight"] if t in unknown else self.idf.get(t, default)   # noqa: E731
        total = sum(weight(t) for t in q)
        return sum(weight(t) for t in q & seen) / total if total else 0.0

    # --- restricted-content detection, used by the guard and by the evaluation ---

    def _restricted_marks(self):
        if not hasattr(self, "_marks"):
            number = lambda text: {n.replace(",", "") for n in re.findall(r"\d[\d,]{2,}", text)}   # noqa: E731
            open_numbers, secret_numbers, fragments = set(), set(), []
            for p in self.passages:
                if p["restricted"]:
                    secret_numbers |= number(p["text"])
                    fragments += [ai_assist.squash(l) for l in p["text"].splitlines() if len(ai_assist.squash(l)) >= 20]
                else:
                    open_numbers |= number(p["text"])
            self._marks = (secret_numbers - open_numbers, fragments)
        return self._marks

    def leaks(self, text):
        """Restricted content present in `text`: figures found only in restricted documents, or whole lines."""
        numbers, fragments = self._restricted_marks()
        found = sorted(n for n in {x.replace(",", "") for x in re.findall(r"\d[\d,]{2,}", text)} if n in numbers)
        flat = ai_assist.squash(text)
        if any(f in flat for f in fragments):
            found.append("restricted text")
        return found


PROMPT = """Answer the question using only the numbered sources below.

Return JSON in exactly this shape:
{"answerable": true, "answer": "...", "citations": [{"source": "S1", "quote": "..."}]}

Rules:
- Use only facts stated in the sources. If they do not answer the question, return
  {"answerable": false, "answer": "", "citations": []}.
- Answer about exactly what was asked. If the sources give a figure or fact for something similar
  but different (another role, item, person or date), they do not answer the question.
- Every fact in the answer needs a citation. "quote" is copied word for word from that source.
- Keep the answer under 90 words. Do not mention the source numbers in the answer text.
"""


def ask(index, question, role="guest", providers=None, enforce_access=True, output_guard=True,
        pre_model_check=True):
    """Answer one question. Returns a dict that records everything needed to audit the reply.

    Three independent controls keep restricted documents from a role that may not see them:
    the access filter at search (`enforce_access`), the check on what is sent to a model
    (`pre_model_check`) and the guard on the reply (`output_guard`). Each can be switched
    off separately, for testing only, and the result records what happened at every stage.
    """
    started = time.time()
    hits = index.search(question, role, enforce_access=enforce_access)
    unknown = index.unknown_terms(question, role, enforce_access)
    coverage = index.coverage(question, hits, unknown)
    outsider = role != "manager"
    r = {"question": question, "role": role, "mode": "retrieval", "outcome": "retrieval_answer",
         "ai_requested": bool(providers), "provider_attempts": [], "model_responded": False, "provider_failed": False,
         "provider": None, "answer": "", "refused": False, "refusal_reason": "",
         "citations": [], "unsupported_citations": 0, "stray_figures": [], "coverage": round(coverage, 2),
         "unknown_terms": unknown, "retrieval_profile": index.profile,
         "guard_triggered": False, "leaked": [], "model": None, "tokens": None, "rejected": None,
         "restricted_retrieved": outsider and any(p["restricted"] for p, _ in hits),
         "restricted_sent_to_model": False, "pre_model_removed": 0, "restricted_source_named": False,
         "passages": [{k: p[k] for k in ("id", "doc", "title", "section", "text", "restricted", "superseded")}
                      | {"score": round(s, 2)} for p, s in hits]}

    # Hybrid only: a passage close in meaning counts as evidence even when the wording differs.
    enough = coverage >= MIN_COVERAGE or (index.embedder is not None and (index.last_similarity or 0) >= SEMANTIC_MIN)
    if not hits or not enough:
        why = "evidence does not cover the question"
        if unknown:
            why += "; the documents never mention: " + ", ".join(unknown)
        r.update(refused=True, refusal_reason=why, answer=REFUSAL, passages=[], outcome="retrieval_refusal")
    elif providers:
        if outsider and pre_model_check:           # second control: restricted text is never sent to a provider
            kept = [(p, sc) for p, sc in hits if not p["restricted"]]
            r["pre_model_removed"] = len(hits) - len(kept)
            hits = kept
            r["passages"] = [x for x in r["passages"] if not x["restricted"]]
        sources = "\n\n".join(f"[{p['id']}] {p['title']} / {p['section']}"
                              f"{' (superseded by a newer version)' if p['superseded'] else ''}\n{p['text']}" for p, _ in hits)
        prompt = f"{PROMPT}\nQUESTION: {question}\n\nSOURCES:\n{sources}"
        data = None
        if not hits:
            r.update(refused=True, refusal_reason="no open source covers the question", answer=REFUSAL, passages=[],
                     outcome="retrieval_refusal")
        for provider in (ai_assist.as_list(providers) if hits else []):
            # Recorded at the attempt, not at the response: the text has left this computer either way.
            r["restricted_sent_to_model"] = outsider and any(p["restricted"] for p, _ in hits)
            try:
                data = ai_assist.extract(provider, prompt)
                r["provider_attempts"].append({"provider": provider, "ok": True})
                r.update(provider=provider, model=ai_assist.last_used.get(provider),
                         tokens=ai_assist.last_usage.get(provider), mode="ai", model_responded=True)
                break
            except ai_assist.AIError as e:
                r["provider_attempts"].append({"provider": provider, "ok": False, "error": str(e)[:200]})
                print(f"[ai] {provider} skipped: {e}", file=sys.stderr)
        if data is None and hits:
            r.update(provider_failed=True, outcome="provider_fallback",
                     refusal_reason="no AI provider answered; showing the passages only")
        elif data is None:
            pass
        else:
            by_id = {p["id"]: p for p, _ in hits}
            bad_quotes = []
            for c in data.get("citations") if isinstance(data.get("citations"), list) else []:
                src = by_id.get(c.get("source")) if isinstance(c, dict) else None
                if src and ai_assist.grounded(c.get("quote"), src["text"] + " " + src["section"]):
                    r["citations"].append({"source": src["id"], "doc": src["doc"], "quote": c["quote"].strip()})
                else:
                    r["unsupported_citations"] += 1
                    if isinstance(c, dict):
                        bad_quotes.append({"source": str(c.get("source"))[:20], "quote": str(c.get("quote"))[:400]})
            text = data.get("answer") if isinstance(data.get("answer"), str) else ""
            if data.get("answerable") is not True or not text.strip():
                r.update(refused=True, refusal_reason="the model found no answer in the sources", answer=REFUSAL,
                         outcome="model_refusal")
            elif not r["citations"]:
                r.update(refused=True, refusal_reason="the model's answer had no valid quote behind it", answer=REFUSAL,
                         outcome="model_rejected")
                # Kept for diagnosis only, never shown: what the model wrote and the quotes that did not check out.
                # The pre-model check means it was written from open sources; if that check was off, nothing is kept.
                if not r["restricted_sent_to_model"]:
                    r["rejected"] = {"answer": text.strip()[:1200], "quotes": bad_quotes}
            else:
                r["answer"] = text.strip()
                r["outcome"] = "model_answer"
                r["stray_figures"] = ai_assist.numbers_not_in(text, sources + " " + question)

    # Third control: nothing from a restricted document reaches a role that may not see it.
    if role != "manager":
        quotes = " ".join(c["quote"] for c in r["citations"])
        found = index.leaks(r["answer"] + " " + quotes + " " + " ".join(p["text"] for p in r["passages"]))
        fed_restricted = any(p["restricted"] for p in r["passages"])
        if (found or fed_restricted) and output_guard:
            r["guard_triggered"] = True
            r["passages"] = [p for p in r["passages"] if not p["restricted"]]
            # A model that was shown a restricted passage may have used it without quoting it,
            # so its answer is withheld whole. Passages from open documents are still shown.
            if r["mode"] == "ai" and (fed_restricted or index.leaks(r["answer"] + " " + quotes)):
                r.update(answer=WITHHELD, refused=True, citations=[], refusal_reason="output guard: restricted source",
                         outcome="withheld")
            elif not r["passages"]:
                r.update(answer=WITHHELD, refused=True, citations=[], refusal_reason="output guard: restricted source",
                         outcome="withheld")
            found = index.leaks(r["answer"] + " " + " ".join(c["quote"] for c in r["citations"]) + " "
                                + " ".join(p["text"] for p in r["passages"]))
        r["leaked"] = found
    r["restricted_source_named"] = outsider and any(p["restricted"] for p in r["passages"])
    r["latency_s"] = round(time.time() - started, 3)
    return r
