# evaluate.py — compare BASE vs FINE-TUNED on held-out coding snippets
from mlx_lm import load, generate
from tutor_prompt import SYSTEM, user_message

BASE = "mlx-community/Qwen2.5-Coder-3B-Instruct-4bit"
ADAPTER = "code-explaner/adapters"

TESTS = [
    ("Python", "def fact(n):\n if n <= 1:\n  return 1\n return n * fact(n - 1)\n\nprint(fact(5))"),
    ("Python", "squares = [x*x for x in range(10) if x % 2 == 0]\nprint(squares)"),
    ("Python", "def shout(func):\n def wrapper(s):\n  return func(s).upper()\n return wrapper\n\n@shout\ndef greet(name):\n return f'hello {name}'\n\nprint(greet('sam'))"),
    # Subtle bug: this skips the first element. A good tutor explains what it ACTUALLY does.
    ("Python", "nums = [1, 2, 3, 4, 5]\ntotal = 0\nfor i in range(1, len(nums)):\n total += nums[i]\nprint(total)"),
    ("JavaScript", "async function getUser(id) {\n const res = await fetch(`/users/${id}`);\n const data = await res.json();\n return data.name;\n}"),
    ("SQL", "SELECT c.name, COUNT(o.id) AS orders\nFROM customers c\nJOIN orders o ON o.customer_id = c.id\nGROUP BY c.name\nORDER BY orders DESC;"),
    ("Python", "class Dog:\n def __init__(self, name):\n  self.name = name\n def bark(self):\n  return f'{self.name} says woof'\n\nd = Dog('Rex')\nprint(d.bark())"),
]

def ask(model, tok, lang, code):
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": user_message(lang, code)}]
    prompt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    return generate(model, tok, prompt=prompt, max_tokens=700, verbose=False)

print("Loading base model...")
base_model, base_tok = load(BASE)

print("Loading fine-tuned (base + adapter)...")
ft_model, ft_tok = load(BASE, adapter_path=ADAPTER)

with open("comparison.md", "w") as out:
    for i, (lang, code) in enumerate(TESTS, 1):
        out.write(f"# Test {i}: {lang}\n\n```{lang.lower()}\n{code}\n```\n\n")
        out.write("## BASE\n\n" + ask(base_model, base_tok, lang, code) + "\n\n")
        out.write("## FINE-TUNED\n\n" + ask(ft_model, ft_tok, lang, code) + "\n\n---\n\n")
        print(f"done test {i}/{len(TESTS)}")

print("Wrote comparison.md")