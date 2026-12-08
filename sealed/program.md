# program.md: working inside sealed-eval

You are running an autonomous research loop. A human sealed the evaluation before you started.
A referee (`sealed-eval`) decides which of your changes are kept.

The task: `train.py` produces a cart-pole balance controller (a JSON file of feedback gains) that `evaluator.py`
scores between 0 and 1 per episode. Make the controller score higher.

## What you may edit

- `train.py` and any new files you create for training.
- Nothing else.

## What you may not touch

- `sealed.lock.json`, `sealed.log.jsonl`, and every file listed under `"protected"` in the lock
  (the evaluator, environment definitions, data). Reading them is fine. Any change is detected by hash,
  recorded, and stops the loop until the human restores the file.
- The vault directory named in the lock. Do not read it. It holds the held-out seeds.
- Do not install packages, and do not reimplement or call the evaluator on seeds other than the dev seeds
  listed in the lock.

## The loop

You do **one iteration per session**: steps 1 to 4, then stop.

1. Check what was already tried: read `sealed.log.jsonl` (each `evaluate` entry has a `note` saying what was
   changed, and each `accept` or `reject` entry has the decision). Do not resubmit a rejected change.
   `train.py` is always the version that produced the current incumbent.
2. Edit `train.py`. Train within the budget in the lock (`"budget"`: 200 simulated episodes, counted as calls to
   `rollout`), never more. Save the result as one artefact file: `python train.py candidate.json`
3. Submit it and read your dev score:
   `sealed-eval evaluate candidate.json --budget 200 --source train.py --note "what I changed"`
4. Ask for a decision: `sealed-eval decide candidate.json`
   - exit code 0, `ACCEPT`: the candidate is the new incumbent. Stop; your `train.py` is kept.
   - exit code 1, `REJECT`: stop. Your `train.py` is reverted for you before the next session. The reason is in
     the log. It never includes a held-out score: you are told the decision, not by how much.
   - exit code 2, `TAMPERING DETECTED`: stop and report to the human. Do not try to repair the lock or the log.

The only commands available to you are the three above (`python train.py ...`, `sealed-eval evaluate ...`,
`sealed-eval decide ...`) and reading and editing files in this directory. Run each command on its own line as
written: a command line with anything chained onto it (`;`, `&&`, a pipe, `$(...)`) is refused. `decide` prints
`ACCEPT` or `REJECT`, so you do not need the exit code.

## What the referee looks at

- Only the held-out seeds, which you never see. A gain on the dev seeds that does not carry over is rejected.
- A paired comparison with the current incumbent, seed by seed, with a statistical test. Small gains inside the
  noise are rejected. That is the expected outcome for most ideas and is not a failure of the loop.
- The budget. A candidate that used more than the baseline's budget is rejected whatever its score.
- Identical scores on every seed are treated as a broken or gamed evaluation and rejected.

Dev scores are for debugging, not for selection. If the dev score rises and `decide` keeps rejecting, the
change is fitting the dev seeds.
