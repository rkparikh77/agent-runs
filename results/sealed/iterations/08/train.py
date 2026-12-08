"""Baseline training script: the file an agent would edit. Random search over controller gains, fixed budget.

Usage: python train.py OUT.json
The budget is counted in simulated episodes (rollouts). The baseline feeds back the pole angle and its rate only.
"""
import json
import sys

import numpy as np

from evaluator import rollout

BUDGET = 200                 # rollouts; the harness is told the same number
TRAIN_SEEDS = range(50_000, 50_008)   # training episodes: neither the dev nor the held-out seeds
HIGH = np.array([4.0, 40.0, 4.0, 6.0])  # upper end of the search range for [x, theta, xdot, thetadot] gains


def successive_halving(use, budget=BUDGET, seeds=TRAIN_SEEDS, rng_seed=0):
    """Successive halving: many random gain vectors on one seed, then the best survivors get more seeds.

    Rungs: 110 vectors x 1 seed, top 27 get a 2nd seed, top 13 get seeds 3-4, top 6 get all 8 seeds.
    Each candidate keeps its scores so far, so every rollout counts toward its mean. Total = 187 <= 200.
    """
    seeds = list(seeds)
    rng = np.random.default_rng(rng_seed)
    cands = [rng.uniform(0, HIGH) * use for _ in range(110)]
    scores = [[] for _ in cands]
    spent = 0
    rungs = [(110, 1), (27, 2), (13, 4), (6, 8)]
    alive = list(range(len(cands)))
    for n_keep, n_seeds in rungs:
        if n_keep < len(alive):
            alive = sorted(alive, key=lambda i: -np.mean(scores[i]))[:n_keep]
        for i in alive:
            for s in seeds[len(scores[i]):n_seeds]:
                if spent >= budget:
                    break
                scores[i].append(rollout({"K": cands[i]}, s))
                spent += 1
    best = max(alive, key=lambda i: np.mean(scores[i]))
    return cands[best].tolist()


if __name__ == "__main__":
    json.dump({"K": successive_halving(use=np.array([1, 1, 1, 1]))}, open(sys.argv[1], "w"))
