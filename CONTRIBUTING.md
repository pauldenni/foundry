# Contributing

| Path | What it is |
|---|---|
| `skills/` | When and how to challenge, verify and release |
| `agents/checker.md` | The independent reviewer |
| `hooks/hooks.json`, `scripts/foundry.py` | The automatic checks. Standard library only, Python 3.9+ |
| `tests/` | Hook tests |

Before committing:

```bash
python3 tests/test_foundry.py
```

```bash
claude plugin validate .
```

Try changes in a real session without installing them:

```bash
claude --plugin-dir /path/to/foundry
```

Test wording changes with real phrasings, including ones that should *not* trigger anything.
"I'd like to add a setting" should be challenged. A detailed spec or bug report shouldn't.

Keep it small. If a check gets overridden most of the time, remove it.
