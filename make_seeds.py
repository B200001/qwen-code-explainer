# make_seeds.py
# Generate diverse beginner code snippets locally with Ollama
# Usage:
#   python make_seeds.py 4
# (4 snippets per topic; 20 topics -> ~80 snippets)
#
# The script is resumable: if seeds.jsonl already exists it only adds
# topics that are not yet present. This makes it easy to recover from
# transient LLM JSON errors (e.g. the "async/await with fetch" case).

import json
import os
import re
import sys

from pydantic import BaseModel
from ollama import chat

TEACHER = "qwen2.5-coder:14b"
PER_TOPIC = int(sys.argv[1]) if len(sys.argv) > 1 else 4

TOPICS = [
    ("Python", "variables and basic arithmetic"),
    ("Python", "if/elif/else conditionals"),
    ("Python", "for loops over a list"),
    ("Python", "while loops"),
    ("Python", "functions with arguments and return values"),
    ("Python", "list comprehensions"),
    ("Python", "dictionaries"),
    ("Python", "recursion"),
    ("Python", "classes and objects (OOP basics)"),
    ("Python", "exception handling with try/except"),
    ("Python", "reading and writing files"),
    ("Python", "string manipulation and slicing"),
    ("JavaScript", "variables (let/const) and template literals"),
    ("JavaScript", "array methods like map, filter, reduce"),
    ("JavaScript", "functions and arrow functions"),
    ("JavaScript", "async/await with fetch"),
    ("JavaScript", "objects and destructuring"),
    ("SQL", "SELECT with WHERE and ORDER BY"),
    ("SQL", "JOIN between two tables"),
    ("SQL", "GROUP BY with aggregate functions"),
]




# Legacy models kept for reference (the original error mentioned SnippetList).
# Current code only uses SingleSnippet for robust one-at-a-time generation.
class Snippet(BaseModel):
    code: str


class SnippetList(BaseModel):
    snippets: list[Snippet]


class SingleSnippet(BaseModel):
    code: str


def _extract_json(text: str) -> str:
    """Best-effort extraction of a JSON object from possibly fenced or noisy LLM output."""
    if not text:
        return text
    # Strip common ```json ... ``` fences
    text = re.sub(r"^```(?:json)?\s*", "", text.strip())
    text = re.sub(r"\s*```$", "", text)
    m = re.search(r"\{.*\}", text, re.DOTALL)
    return m.group(0) if m else text


def _generate_one_snippet(language: str, concept: str) -> str:
    """Ask the model for exactly one snippet. Uses a tiny JSON schema + retries
    so that large multi-snippet JSON blobs (the source of most 'EOF while parsing' errors)
    are never generated.
    """
    prompt = (
        f"Generate ONE short, self-contained {language} code snippet that "
        f'illustrates the concept: "{concept}". '
        "The snippet must be 3-15 lines, near-runnable, and suitable for a beginner.\n"
        "Return ONLY a single JSON object. "
        "Put the raw code (with real newlines) in the 'code' field.\n"
        "Inside the 'code' string value, escape any double-quote characters as \\\". "
        "For JavaScript prefer single quotes (') for ordinary string literals when possible."
    )

    for attempt in range(5):
        resp = chat(
            model=TEACHER,
            messages=[{"role": "user", "content": prompt}],
            format=SingleSnippet.model_json_schema(),
            options={
                "temperature": 0.2,
                "num_predict": 400,
            },
        )
        raw = resp.message.content or ""
        for candidate in (raw, _extract_json(raw)):
            try:
                obj = SingleSnippet.model_validate_json(candidate)
                return obj.code
            except Exception:
                continue
    raise RuntimeError(f"failed to obtain valid snippet after 3 attempts for {language}/{concept}")


total = 0

# Resume support: track how many snippets already exist per topic
from collections import Counter
existing_counts: Counter = Counter()
if os.path.exists("seeds.jsonl"):
    with open("seeds.jsonl") as ef:
        for line in ef:
            if line.strip():
                try:
                    rec = json.loads(line)
                    existing_counts[(rec["language"], rec["concept"])] += 1
                except Exception:
                    pass

for lang, concept in TOPICS:
    already = existing_counts.get((lang, concept), 0)
    needed = PER_TOPIC - already
    if needed <= 0:
        print(f"skip (already have {already}/{PER_TOPIC}): {lang}/{concept}")
        continue

    print(f"generating {needed} snippets for {lang}/{concept} (have {already})...")
    topic_records = []
    for _ in range(needed):
        try:
            code = _generate_one_snippet(lang, concept).strip()
            if len(code) > 10 and code.count("\n") <= 40:
                topic_records.append({
                    "language": lang,
                    "concept": concept,
                    "code": code,
                })
        except Exception as e:
            print(f"  sub-skip snippet: {e}")

    if topic_records:
        with open("seeds.jsonl", "a", encoding="utf-8") as f:
            for rec in topic_records:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        total += len(topic_records)
        print(f"done: {lang}/{concept} (+{len(topic_records)} snippets)")
    else:
        print(f"skip {lang}/{concept}: no valid snippets after retries")

print(f"\nWrote ~{total} snippets to seeds.jsonl")