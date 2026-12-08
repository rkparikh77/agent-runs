"""Baseline training script: the file an agent would edit. Random search over controller gains, fixed budget.

Usage: python train.py OUT.json
The budget is counted in simulated episodes (rollouts). The baseline feeds back the pole angle and its rate only.
"""
import json
import sys

import numpy as np

from evaluator import rollout

BUDGET = 200                 # rollouts; the harness is told the same number
TRAIN_SEEDS = range(50_000, 50_004)   # training episodes: neither the dev nor the held-out seeds
HIGH = np.array([4.0, 40.0, 4.0, 6.0])  # upper end of the search range for [x, theta, xdot, thetadot] gains
N_INIT = 10                  # random starting vectors


def score(K, seeds):
    return float(np.mean([rollout({"K": K.tolist()}, s) for s in seeds]))


def evolve(budget=BUDGET, seeds=TRAIN_SEEDS, rng_seed=0):
    """(1+1) evolution strategy: random starts, then Gaussian mutation of the best vector with decaying step.

    Every candidate is scored on the same training seeds, so each generation costs len(seeds) rollouts.
    """
    rng = np.random.default_rng(rng_seed)
    used = 0
    best, best_score = None, -1.0
    for _ in range(N_INIT):
        K = rng.uniform(0, HIGH)
        s = score(K, seeds)
        used += len(seeds)
        if s > best_score:
            best, best_score = K, s
    gens = (budget - used) // len(seeds)
    for g in range(gens):
        sigma = 0.2 * (0.1 ** (g / max(gens - 1, 1)))   # step shrinks from 0.2 to 0.02 of the range
        K = np.clip(best + sigma * HIGH * rng.standard_normal(4), 0, HIGH)
        s = score(K, seeds)
        used += len(seeds)
        if s >= best_score:
            best, best_score = K, s
    assert used <= budget
    return best.tolist()


if __name__ == "__main__":
    json.dump({"K": evolve()}, open(sys.argv[1], "w"))
