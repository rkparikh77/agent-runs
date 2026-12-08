"""Training script: random global search followed by local refinement around the best gains, fixed budget.

Usage: python train.py OUT.json
The budget is counted in simulated episodes (rollouts). Uses all four gains [x, theta, xdot, thetadot].
"""
import json
import sys

import numpy as np

from evaluator import rollout

BUDGET = 200                 # rollouts; the harness is told the same number
TRAIN_SEEDS = range(50_000, 50_004)   # training episodes: neither the dev nor the held-out seeds
HIGH = np.array([4.0, 40.0, 4.0, 6.0])  # upper end of the search range for [x, theta, xdot, thetadot] gains


def mean_score(K, seeds):
    return np.mean([rollout({"K": K}, s) for s in seeds])


def refine_search(use, budget=BUDGET, seeds=TRAIN_SEEDS, rng_seed=0):
    """Spend half the candidates on uniform random gain vectors, the other half on Gaussian perturbations
    of the current best with a shrinking step. Each candidate costs len(seeds) rollouts."""
    rng = np.random.default_rng(rng_seed)
    n = budget // len(seeds)
    n_global = n // 2
    n_local = n - n_global
    best, best_score = None, -1.0
    for _ in range(n_global):
        K = rng.uniform(0, HIGH) * use
        s = mean_score(K, seeds)
        if s > best_score:
            best, best_score = K, s
    for i in range(n_local):
        frac = i / max(1, n_local - 1)
        sigma = 0.15 * (1.0 - frac) + 0.02
        K = np.clip(best + rng.normal(0.0, sigma, size=HIGH.shape) * HIGH * use, 0, HIGH) * use
        s = mean_score(K, seeds)
        if s > best_score:
            best, best_score = K, s
    return best.tolist()


if __name__ == "__main__":
    json.dump({"K": refine_search(use=np.array([1, 1, 1, 1]))}, open(sys.argv[1], "w"))
