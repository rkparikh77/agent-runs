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


def random_search(use, budget=BUDGET, seeds=TRAIN_SEEDS, rng_seed=0):
    """Try budget // len(seeds) random gain vectors (only the gains flagged in `use`); keep the best mean score."""
    rng = np.random.default_rng(rng_seed)
    best, best_score = None, -1.0
    for _ in range(budget // len(seeds)):
        # log-uniform sampling so small gains get as much coverage as large ones
        K = np.exp(rng.uniform(np.log(0.05), np.log(HIGH))) * use
        score = np.mean([rollout({"K": K}, s) for s in seeds])
        if score > best_score:
            best, best_score = K, score
    return best.tolist()


if __name__ == "__main__":
    json.dump({"K": random_search(use=np.array([1, 1, 1, 1]))}, open(sys.argv[1], "w"))
