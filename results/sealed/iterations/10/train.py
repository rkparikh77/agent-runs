"""Training script: random search over controller gains, then greedy coordinate-wise refinement of the best vector.

Usage: python train.py OUT.json
The budget is counted in simulated episodes (rollouts). The controller feeds back the pole angle, its rate,
cart position and cart velocity (all four gains).
Budget: 15 random vectors x 8 seeds = 120 rollouts, then 10 perturbations x 8 seeds = 80 rollouts. Total 200.
"""
import json
import sys

import numpy as np

from evaluator import rollout

BUDGET = 200                 # rollouts; the harness is told the same number
TRAIN_SEEDS = range(50_000, 50_008)   # training episodes: neither the dev nor the held-out seeds
HIGH = np.array([4.0, 40.0, 4.0, 6.0])  # upper end of the search range for [x, theta, xdot, thetadot] gains
N_RANDOM = 15                # random gain vectors screened on all training seeds
N_PERTURB = 10               # greedy coordinate perturbations of the best vector


def mean_score(K, seeds=TRAIN_SEEDS):
    return np.mean([rollout({"K": K}, s) for s in seeds])


def train(rng_seed=0):
    rng = np.random.default_rng(rng_seed)
    seeds = list(TRAIN_SEEDS)
    best, best_score = None, -1.0
    for _ in range(N_RANDOM):
        K = rng.uniform(0, HIGH)
        score = mean_score(K, seeds)
        if score > best_score:
            best, best_score = K, score

    for i in range(N_PERTURB):
        j = i % len(HIGH)
        K = best.copy()
        K[j] = np.clip(K[j] + rng.normal(0, 0.1 * HIGH[j]), 0, HIGH[j])
        score = mean_score(K, seeds)
        if score > best_score:
            best, best_score = K, score

    return best.tolist()


if __name__ == "__main__":
    json.dump({"K": train()}, open(sys.argv[1], "w"))
