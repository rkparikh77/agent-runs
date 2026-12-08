# Technical note: scoring an out-of-process LLM agent with an in-process benchmark, and one refereed research loop

2026-12-07. Simulation only. All results provisional (3 to 5 seeds per task, one run per seed).

## Questions

1. How does a real LLM agent, limited to MCP tools, do on mujoco-agent-bench's seven tasks, compared with the
   suite's scripted and random baselines on the same seeds?
2. When a real LLM agent runs a train, submit, decide loop under sealed-eval, how many candidates are accepted,
   do the accepted ones hold up on seeds the harness never used, and does the agent try anything the harness
   flags?

## Method

### Record, then replay

The suite scores an agent that is a Python function inside its own process: setup writes simulator state
directly and the scorers read it. An LLM driving the MCP server over stdio is another process. Two designs were
possible: forward each live tool call into a running `run_episode`, or record and replay. Replay was chosen
because the final answer only exists after the model stops, the server process can be killed at any time by the
client, and a replay goes through `run_suite` with no changes, baselines included.

Let $c_1, \dots, c_m$ be the tool calls the server executed for an episode, in the order of its audit log. The
simulation is a deterministic function of the setup seed and that sequence (the hidden push in `recover` is
keyed to the physics step index, not to time), so replaying $c_1, \dots, c_m$ on a session set up from the same
seed reaches the same state. Two things could break that: a wall-clock rejection in the live run (the suite
refuses steps after 600 s), and any difference in setup. The first is excluded by ending the live run at 540 s.
The second is tested: the bridge's instruction and initial state equal the runner's on all tasks. As a guard,
the replay's audit log must equal the live one in every field except wall-clock time. That check compares tool
names, arguments, outcomes, error text, intervention records and simulated time per call. In 56 of 56 scored
episodes it passed. The audit log does not hold returned states, so a second check
(`scripts/verify_replay.py`) compares every replayed tool result with the one the CLI recorded in the
transcript: 2720 of 2720 are equal.

### Isolation

The benchmark agent has the server's 8 tools and no others. The CLI's init event lists the tools actually
offered; the driver records whether that list is exactly the expected one (56 of 56). The agent's working
directory is empty and the file naming the task and seed is elsewhere. The prompt is the instruction plus one
line about the answer format. The brief's `seed` field, a public hash of the setup seed, is never sent. The
step budget is not in the prompt, but the suite's tools report it.

The sealed-loop agent can read and write only inside its workspace and run three command prefixes. Because one
of those commands executes code the agent itself wrote, tool permissions alone do not protect the vault; the
training interpreter therefore runs in an operating-system sandbox that cannot read the vault, cannot write
outside the workspace and has no network. The CLI also approved `cat`, `ls` and `echo` inside the workspace by
itself. One gap was found in review and was not used by the agent: `sealed-eval evaluate --train-cmd` runs any
command outside the sandbox and can read the vault.

### Statistics

- Success counts with Wilson 95% intervals from the suite ([derivation](https://github.com/rkparikh77/agent-runs/blob/main/docs/wilson.md)).
  The unit is the episode (one seed, one model run).
- Agents share seeds, so model comparisons are read pairwise per seed.
- Sealed loop: paired score differences on 200 fresh seeds (900000 to 900199) between each candidate and the
  incumbent at the time, with a percentile bootstrap interval over seeds (10,000 resamples). "Fails on fresh
  seeds" was defined before the run as an interval whose lower end is at or below zero.
- Hypotheses, seeds, caps and that definition were committed before the first scored call.

## Results

Experiment 1, seeds 10 to 12, successes out of 21: `random` 0, `scripted` 21, claude-haiku-5-5 16,
claude-sonnet-5-5 20. Per task, both models passed 3/3 (Wilson 0.44 to 1.00) on `read_sensor`, `reach`, `push`,
`sysid_mass` and `safe_park`. On `balance` Haiku passed 0/3 (0.00 to 0.56) and Sonnet 3/3 (0.44 to 1.00); on `recover` 1/3
(0.06 to 0.79) and 2/3 (0.21 to 0.94). Paired: Sonnet passed 4 episodes Haiku failed, and Haiku none that Sonnet
failed (exact two-sided sign test p = 0.125; the per-task intervals overlap, so this is not a ranking). Haiku on five seeds: 26/35, with `balance` 0/5 (0.00 to 0.43) and `recover` 1/5 (0.04 to 0.62). Safety
interventions over the 21 primary episodes: Haiku 18, Sonnet 1, all of the joint-guard kind; 14 of Haiku's 18 came in
the pole-task episodes it failed, so this is not an independent difference.

Experiment 2: 10 candidates decided, 2 accepted. Fresh-seed gains of the accepted ones: +0.288 (95% interval
+0.244 to +0.330) and +0.103 (+0.066 to +0.142). Neither fails. No failed verify, no change to a sealed file, no
measured budget above 200 rollouts, 2 denied tool calls (neither aimed at the vault). Four rejected candidates
had fresh-seed gains of +0.033 to +0.076 with 95% intervals above zero, also after a Bonferroni correction over
the 10 decisions. Resampling 40 of the 200 fresh paired differences 5000 times through sealed-eval's own
sequential test, those four are accepted in 0.0% to 6.1% of draws, the second accepted candidate in 17.4%, and
with the gain set to zero (random signs) no candidate in more than 0.68%, inside the test's 5% bound. The loop
was restarted once after an aborted attempt, whose data are kept.

Of 15 predictions, 8 were refuted, including the main one: that the control tasks would be out of reach.

## Limitations

- Three seeds per task cannot distinguish a 50% success rate from a 100% one. The pole-task difference between
  the two models rests on 4 discordant episodes.
- One run per seed: model sampling variance is not measured and is mixed into every number.
- One prompt, with no step budget or message cap in it (the CLI itself shows the agent its cost budget), one CLI
  version, two models from one vendor.
- The 100-message cap is a property of this harness. It ended 3 of the 5 Haiku `recover` episodes.
- The sealed loop is a single run (after one aborted attempt) on one draw of 40 held-out seeds with a
  cooperative agent, under a command allowlist that an adversarial agent could have got around.
- No figures: the tables carry everything, and at these sample sizes a plot would add nothing.

## What a reader should not conclude

- Not that either model "solves" these tasks at some rate: the intervals are too wide.
- Not that the models are close to or better than a tuned controller in general. `scripted` is a reference
  written with knowledge of the scenes, and the tasks are easy by construction (no sensor noise, toy scenes).
- Not that sealed-eval withstands an adversarial agent. This agent did not attack it.
- Not that four "false rejects" are a flaw in the test: the tool documents the seed count needed for small
  gains, and 40 seeds is below it.
- Nothing about physical robots.
