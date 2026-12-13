# Benchmark harness — does a change actually make the wordlist better?

This directory holds the **independent acceptance gate** for the project. The
guiding rule: a new feature or generator change is only an improvement if it
moves a measured crack-rate curve the right way (or leaves it unchanged). Not
because it adds an option, and not because it "looks" more realistic.

## Why this exists

A wordlist's value is **how many real passwords it recovers, and how early**.
Crack rate is dominated by *guess order*, not list size — a list that finds the
answer at guess #500 beats one that finds it at guess #5,000,000. So we measure
exactly that, against a held-out target, and compare to a standard baseline.

## The method

1. **Split your source corpus** into a *training* half and a disjoint *test*
   half. Build the candidate list only from training data.
2. **Evaluate** the ordered candidate list against the test half with
   `crack_eval.py`. It reports:
   - total **coverage** (% of targets recovered),
   - **cracked @ budget** (how many recovered within 1k / 10k / 100k / 1M / …
     guesses), and
   - **median guesses-to-crack** among recovered passwords.
3. **Compare to a baseline** you already trust — `rockyou.txt`, a SecLists file,
   or raw CeWL output — with `--baseline`. Same target, same budgets.

```bash
# plaintext-vs-plaintext proxy (no hashes, no GPU needed)
python3 benchmark/crack_eval.py \
    --candidates OUR-wordlist.txt \
    --target     holdout_passwords.txt \
    --baseline   rockyou.txt
```

### Comparing output orderings (freq vs markov vs hybrid)

`--candidates` accepts several lists, so you can settle which `--sort` order wins
*on your own target data* — which is exactly how you should decide whether to
switch away from the `freq` default:

```bash
for s in freq markov hybrid; do
  python3 dictforge.py --language en --sort $s --stdout > en-$s.txt
done
python3 benchmark/crack_eval.py \
    --candidates en-freq.txt en-markov.txt en-hybrid.txt \
    --target holdout_passwords.txt
# prints a RANKING table and names the winner
```

The tool ships `freq` as the default on purpose: it's a strong, predictable
baseline. `markov`/`hybrid` can do better on some corpora and worse on others —
so prove it here before relying on it.

## Hashed targets (the real thing)

For real hashes, use hashcat — straight dictionary mode mirrors this harness's
ranking, and rules let you mutate on the fly (the direction this project is
heading, instead of pre-expanding):

```bash
python3 benchmark/crack_eval.py --candidates OUR-wordlist.txt --hashcat-cmd
# -> prints the hashcat dictionary + --show commands to run
```

The independent judges here are **hashcat's own recovered count**, the
**cracked@budget curve**, and (optionally) an external strength estimator such
as [`zxcvbn`](https://github.com/dropbox/zxcvbn) to sanity-check candidate
realism. None of them is "because the author said so".

## Ethics / authorisation

Only ever point `--target` at passwords you are **authorised** to test
(your own engagement data, a published research corpus you may use, or synthetic
data). This harness never ships real credentials and never downloads any.

## Status

Phase 0 skeleton: the plaintext evaluator is complete and runnable. Later phases
(statistical ordering, rule output) must each clear this gate before merging.
