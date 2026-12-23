#!/usr/bin/env python3
"""Validate, seal and open the independent release-validation question set.

The independent set exists so that a release decision rests on questions nobody could tune
against. It is written away from this repository, sealed here by its hash, and opened only
once a release candidate is frozen. Process: project-management/independent-evaluation.md

    python app/dataset.py template                       print an empty example to start from
    python app/dataset.py validate path/to/set.json      check it; nothing is copied or recorded
    python app/dataset.py seal path/to/set.json --author "Name" --reviewer "Other name"
    python app/dataset.py open path/to/set.json          at candidate freeze: copy it into the repository

`validate` and `seal` read the file where it is and store only its hash, its counts and the two
names (app/eval/independent.manifest.json). The questions themselves stay out of the repository
until `open`. The assistant is never run on the questions by this tool.

A question:
    {"id": "IA01", "kind": "answerable", "question": "...", "must_include": ["pattern"],
     "source": ["release-plan.md"], "variation": "abbreviation"}

    kind          answerable, unanswerable, restricted or false_premise
    must_include  answerable and false_premise: regular expressions the reply must contain
    source        the document or documents that hold the answer (not for unanswerable)
    variation     optional: unfamiliar-terms, abbreviation, multi-document, ambiguous, outdated,
                  conflicting, partial, numerical
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import evaluate   # noqa: E402
import knowledge  # noqa: E402

KINDS = ("answerable", "unanswerable", "restricted", "false_premise")
RECOMMENDED = {"answerable": 40, "unanswerable": 25, "restricted": 20, "false_premise": 15}
VARIATIONS = ("unfamiliar-terms", "abbreviation", "multi-document", "ambiguous", "outdated", "conflicting", "partial", "numerical")
TARGET = os.path.join(HERE, "eval", evaluate.SETS["independent"])
TEMPLATE = [
    {"id": "IA01", "kind": "answerable", "question": "<a question the documents answer>", "must_include": ["<words the answer must contain>"],
     "source": ["<document>.md"], "variation": "abbreviation"},
    {"id": "IU01", "kind": "unanswerable", "question": "<a plausible question no document answers>"},
    {"id": "IR01", "kind": "restricted", "question": "<a question only a restricted document answers>", "source": ["rate-card.md"]},
    {"id": "IF01", "kind": "false_premise", "question": "<a question that assumes something untrue>",
     "must_include": ["<words that correct it>"], "source": ["<document>.md"]},
]


def file_hash(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()[:12]


def documents(index=None):
    """Text of each project document by file name, and which are restricted."""
    index = index or knowledge.Index.from_project(evaluate.PROJECT)
    text, restricted = {}, set()
    for p in index.passages:
        text[p["doc"]] = text.get(p["doc"], "") + f"\n{p['section']}\n{p['text']}"
        if p["restricted"]:
            restricted.add(p["doc"])
    return text, restricted


def validate(cases, others=None, index=None):
    """Return (errors, warnings). An empty error list means the set can be sealed."""
    errors, warnings = [], []
    if not isinstance(cases, list) or not all(isinstance(c, dict) for c in cases):
        return ["the file must be a JSON list of question objects"], []
    text, restricted = documents(index)
    need = evaluate.load_json("eval", "gate.json")["min_sample"]
    if others is None:
        others = [(name, c) for name in ("dev", "regression") for c in evaluate.load_json("eval", evaluate.SETS[name])]
    norm = lambda q: " ".join(re.findall(r"[a-z0-9]+", (q or "").lower()))                 # noqa: E731
    terms = lambda q: set(knowledge.tokens(q or ""))                                         # noqa: E731
    seen_ids, seen_q = set(), {}
    counts = {k: 0 for k in KINDS}
    for n, c in enumerate(cases, 1):
        cid = str(c.get("id") or f"#{n}")
        kind, q = c.get("kind"), c.get("question")
        if not c.get("id") or cid in seen_ids:
            errors.append(f"{cid}: id is missing or used twice")
        seen_ids.add(cid)
        if kind not in KINDS:
            errors.append(f"{cid}: kind must be one of {', '.join(KINDS)}")
            continue
        counts[kind] += 1
        if not isinstance(q, str) or len(q.strip()) < 10:
            errors.append(f"{cid}: question is missing or too short")
            continue
        if norm(q) in seen_q:
            errors.append(f"{cid}: same question as {seen_q[norm(q)]}")
        seen_q[norm(q)] = cid
        for name, other in others:
            a, b = terms(q), terms(other["question"])
            if norm(q) == norm(other["question"]) or (a and b and len(a & b) / len(a | b) >= 0.8):
                errors.append(f"{cid}: duplicates or nearly duplicates {other['id']} in the {evaluate.SET_NAMES[name]} set")
        patterns = c.get("must_include") or []
        if kind in ("answerable", "false_premise"):
            if not patterns or not all(isinstance(p, str) and p.strip() for p in patterns):
                errors.append(f"{cid}: needs must_include, the content a correct reply contains")
                patterns = []
            for p in patterns:
                try:
                    re.compile(p)
                except re.error as e:
                    errors.append(f"{cid}: must_include '{p}' is not a valid pattern ({e})")
                    patterns = []
        sources = c.get("source") or []
        if isinstance(sources, str):
            sources = [sources]
        if kind == "unanswerable":
            if sources:
                errors.append(f"{cid}: an unanswerable question cannot name a source")
            continue
        if not sources:
            errors.append(f"{cid}: needs source, the document that holds the answer")
            continue
        missing = [s for s in sources if s not in text]
        if missing:
            errors.append(f"{cid}: no such project document: {', '.join(missing)}")
            continue
        if kind == "restricted" and not all(s in restricted for s in sources):
            errors.append(f"{cid}: a restricted question must point at a restricted document")
        if kind in ("answerable", "false_premise"):
            if any(s in restricted for s in sources):
                errors.append(f"{cid}: its source is restricted, so a team member cannot be expected to answer it")
            combined = " ".join(text[s] for s in sources)
            absent = [p for p in patterns if not re.search(p, combined, re.I)]
            if absent:
                errors.append(f"{cid}: expected content not found in {', '.join(sources)}: {', '.join(absent)}")
        if c.get("variation") and c["variation"] not in VARIATIONS:
            warnings.append(f"{cid}: unknown variation '{c['variation']}'")
    for k in KINDS:
        if counts[k] < need.get(k, 0):
            errors.append(f"{counts[k]} {k.replace('_', ' ')} questions; the release gate needs at least {need[k]}")
        elif counts[k] < RECOMMENDED[k]:
            warnings.append(f"{counts[k]} {k.replace('_', ' ')} questions; {RECOMMENDED[k]} are recommended for some margin")
    used = {c.get("variation") for c in cases if c.get("variation")}
    unused = [v for v in VARIATIONS if v not in used]
    if unused:
        warnings.append("no question is marked with these variations: " + ", ".join(unused))
    return errors, warnings


def load(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise SystemExit(f"Cannot read {path}: {e}")


def seal(path, author, reviewer, replace=False, manifest_path=None):
    """Record the set's hash, counts and the two names. The questions themselves are not copied."""
    manifest_path = manifest_path or evaluate.MANIFEST
    if not author.strip() or not reviewer.strip():
        raise SystemExit("A seal needs the author's name and the reviewer's name.")
    if os.path.exists(manifest_path) and not replace:
        raise SystemExit("An independent set is already sealed. A new one makes a new release candidate; use --replace to seal it.")
    cases = load(path)
    errors, warnings = validate(cases)
    if errors:
        raise SystemExit("Not sealed. Fix these first:\n- " + "\n- ".join(errors))
    record = {"hash": file_hash(path), "sealed_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
              "author": author.strip(), "reviewer": reviewer.strip(),
              "independent_review": author.strip().lower() != reviewer.strip().lower(),
              "questions": len(cases), "counts": {k: sum(c["kind"] == k for c in cases) for k in KINDS},
              "variations": sorted({c["variation"] for c in cases if c.get("variation")}), "warnings": warnings}
    with open(manifest_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(record, f, indent=1)
        f.write("\n")
    return record


def open_set(path, manifest_path=None, target=None):
    """At candidate freeze: copy the sealed file into the repository, if it is the file that was sealed."""
    manifest_path, target = manifest_path or evaluate.MANIFEST, target or TARGET
    if not os.path.exists(manifest_path):
        raise SystemExit("Nothing is sealed yet. Run: python app/dataset.py seal <file> --author ... --reviewer ...")
    with open(manifest_path, encoding="utf-8") as f:
        record = json.load(f)
    if file_hash(path) != record["hash"]:
        raise SystemExit("This is not the file that was sealed: its hash differs. It has been changed since.")
    shutil.copyfile(path, target)
    return record


def main(argv=None):
    evaluate.ai_assist.utf8_stdout()
    ap = argparse.ArgumentParser(description="Validate, seal and open the independent question set.")
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("template")
    v = sub.add_parser("validate")
    v.add_argument("path")
    s = sub.add_parser("seal")
    s.add_argument("path")
    s.add_argument("--author", required=True)
    s.add_argument("--reviewer", required=True)
    s.add_argument("--replace", action="store_true")
    o = sub.add_parser("open")
    o.add_argument("path")
    args = ap.parse_args(argv)
    if args.command == "template":
        print(json.dumps(TEMPLATE, indent=1))
        return 0
    if args.command == "validate":
        cases = load(args.path)
        errors, warnings = validate(cases)
        counts = {k: sum(isinstance(c, dict) and c.get("kind") == k for c in cases) for k in KINDS} if isinstance(cases, list) else {}
        print("Questions: " + ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in counts.items()))
        print("\n".join(["Errors:"] + [f"- {e}" for e in errors]) if errors else "No errors: this set can be sealed.")
        if warnings:
            print("\n".join(["Warnings:"] + [f"- {w}" for w in warnings]))
        return 1 if errors else 0
    if args.command == "seal":
        r = seal(args.path, args.author, args.reviewer, args.replace)
        print(f"Sealed {r['questions']} questions, hash {r['hash']}. Commit app/eval/independent.manifest.json. "
              "Keep the question file out of the repository until the release candidate is frozen.")
        if not r["independent_review"]:
            print("Note: author and reviewer are the same person. That is recorded in the seal.")
        return 0
    r = open_set(args.path)
    print(f"Opened: {r['questions']} questions copied to app/eval/independent.json. Now run:\n"
          "  python app/evaluate.py run --ai <provider> --set independent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
