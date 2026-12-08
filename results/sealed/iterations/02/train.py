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


def random_search(use, budget=BUDGET, seeds=TRAIN_SEEDS, rng_seed=0, top_k=10):
    """Two-stage random search over the gains flagged in `use`.

    Stage 1: screen random gain vectors on the first training seed (1 rollout each).
    Stage 2: re-score the top_k screened vectors on all training seeds and keep the best mean.
    Total rollouts = n_screen + top_k * len(seeds), kept within `budget`.
    """
    rng = np.random.default_rng(rng_seed)
    n_screen = budget - top_k * len(seeds)
    candidates = [rng.uniform(0, HIGH) * use for _ in range(n_screen)]
    screened = sorted(
        ((rollout({"K": K}, seeds[0]), i) for i, K in enumerate(candidates)),
        reverse=True,
    )
    finalists = [candidates[i] for _, i in screened[:top_k]]
    best, best_score = None, -1.0
    for K in finalists:
        score = np.mean([rollout({"K": K}, s) for s in seeds])
        if score > best_score:
            best, best_score = K, score
    return best.tolist()


if __name__ == "__main__":
    json.dump({"K": random_search(use=np.array([1, 1, 1, 1]))}, open(sys.argv[1], "w"))
