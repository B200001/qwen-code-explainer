# make_dataset.py — generate explanations and build data/{train,valid,test}.jsonl
import json, os, random
from ollama import chat
from tutor_prompt import SYSTEM, user_message

TEACHER = "qwen2.5-coder:14b"
random.seed(42)

def explanation_prompt(language, code):
    return (
        f"You are writing beginner training material. Explain the following {language} code "
        "for a complete beginner.\n\n"
        "Follow this structure exactly:\n"
        "- One sentence summarising what the whole snippet does.\n"
        "- A numbered, step-by-step walkthrough that references the specific line(s).\n"
        "- Plain-language definitions of any technical term the first time it appears.\n"
        "- A short 'Key takeaways' section with 2-3 bullet points.\n\n"
        "Rules: warm, encouraging tone; never assume prior knowledge; do NOT rewrite or 'improve' "
        "the code (only explain what is there); if the code has a bug or surprising behaviour, "
        "explain what it ACTUALLY does, honestly. Output ONLY the explanation — no greetings, "
        "no 'Sure!', no 'Here is'.\n\n"
        f"```{language.lower()}\n{code}\n```"
    )

def make_explanation(language, code):
    resp = chat(
        model=TEACHER,
        messages=[{"role": "user", "content": explanation_prompt(language, code)}],
        options={"temperature": 0.4, "num_predict": 1000},
    )
    return resp.message.content.strip()


with open("seeds.jsonl") as f:
    seeds = [json.loads(l) for l in f if l.strip()]

records, seen = [], set()

for i, s in enumerate(seeds, 1):
    lang, code = s["language"], s["code"]
    if code in seen:  # dedupe identical snippets
        continue
    seen.add(code)
    try:
        explanation = make_explanation(lang, code)
    except Exception as e:
        print(f"[{i}/{len(seeds)}] skip (error): {e}")
        continue

    low = explanation.lower()
    if len(explanation) < 120:
        print(f"[{i}/{len(seeds)}] skip (too short)")  # too short
        continue
    if any(b in low for b in ["i cannot", "i'm sorry", "as an ai", "i can't"]):  # refusal-like
        print(f"[{i}/{len(seeds)}] skip (refusal-like)")
        continue

    records.append({"messages": [
        {"role": "system",    "content": SYSTEM},
        {"role": "user",      "content": user_message(lang, code)},
        {"role": "assistant", "content": explanation},
    ]})
    print(f"[{i}/{len(seeds)}] ok ({len(explanation)} chars)")

random.shuffle(records)
n = len(records)
cut = max(10, n // 20)  # ~5% each for valid and test
test, valid, train = records[:cut], records[cut:2*cut], records[2*cut:]

os.makedirs("data", exist_ok=True)
for name, rows in [("train", train), ("valid", valid), ("test", test)]:
    with open(f"data/{name}.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"data/{name}.jsonl -> {len(rows)} examples")