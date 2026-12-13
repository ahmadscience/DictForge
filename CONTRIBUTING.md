# Contributing

Thanks for helping make this the best open-source wordlist tool out there —
contributions of every size are genuinely welcome. 🙌

This project has one firm design rule: **stay simple and dependency-free.** It
runs on the Python 3.6+ standard library and nothing else. Please keep it that
way — a new feature that needs a third-party package is almost always better
done another way.

## Quick start for contributors

```sh
git clone https://github.com/ahmadscience/Wikipedia_Wordlist_Dictionary_Creator.git
cd Wikipedia_Wordlist_Dictionary_Creator

# run it
python3 Wikipedia-Wordlist-Generator.py --help

# run the tests (no pytest required, but it works under pytest too)
python3 tests/test_rules.py
```

## Ways to contribute

- **Found a bug?** Open an issue with the command you ran and what happened.
- **Have an idea?** Open a feature request — especially new languages, cleaning
  rules, or cracker integrations.
- **Writing code?** See the guidelines below, then open a pull request.

## Pull request guidelines

1. **One change per PR.** Small, focused PRs get reviewed and merged faster.
2. **No new dependencies.** Standard library only.
3. **Keep it readable.** Clear names, short functions, a comment only where the
   *why* isn't obvious. Match the existing style.
4. **Add or update a test** when you change behaviour. If your change affects
   crack quality, show a before/after from `benchmark/` (see its README).
5. **Run the checks** before pushing:
   ```sh
   python3 -m py_compile Wikipedia-Wordlist-Generator.py
   python3 tests/test_rules.py
   ```
6. **Update the README / CHANGELOG** if you added a flag or changed output.

## The "deeper, not bigger" principle

We prefer changes that make the output *measurably better* (higher crack rate
per guess, cleaner words, more useful rules) over changes that just add more
switches. If you can back a change with a `benchmark/` result, say so in the PR
— that's the strongest possible argument.

## Responsible use

This tool is for **authorised** security testing, password auditing, research
and education. Please keep contributions aligned with that: features whose only
purpose is abuse (mass targeting, evading defenders, handling stolen data) will
be declined. See [`SECURITY.md`](SECURITY.md) and the Code of Conduct.

By contributing, you agree your work is licensed under the project's
[MIT License](LICENSE).
