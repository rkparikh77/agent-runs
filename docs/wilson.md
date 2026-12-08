# The Wilson score interval used in the tables

The success tables use `mujoco_agent_bench.wilson`, unchanged. This note derives the formula that function
implements, and `tests/test_stats.py` checks the function against the closed forms below.

## Setting and assumptions

- An agent runs $n$ episodes of one task and succeeds in $k$ of them; $\hat p = k/n$.
- Assumption 1: episodes are independent with the same success probability $p$. Here the seeds differ and each
  episode is a fresh model call, so independence is plausible, but the seeds are a fixed small set, not a random
  sample of all seeds.
- Assumption 2: the normal approximation to the binomial is used for the test statistic. At $n = 3$ this is
  rough; the interval is a summary of how little three episodes say, not an exact statement.

## Derivation

Under the assumptions, $\hat p$ has mean $p$ and variance $p(1-p)/n$. The score test keeps every $p$ for which
the standardised distance is at most $z$ (with $z = 1.96$ for 95%):

$$\frac{|\hat p - p|}{\sqrt{p(1-p)/n}} \le z .$$

Unlike the Wald interval, the variance is evaluated at the hypothesised $p$, not at $\hat p$. Squaring and
multiplying by $p(1-p)/n$:

$$(\hat p - p)^2 \le \frac{z^2}{n}\, p(1-p) .$$

Collecting powers of $p$ gives a quadratic inequality:

$$\Bigl(1 + \frac{z^2}{n}\Bigr) p^2 - \Bigl(2\hat p + \frac{z^2}{n}\Bigr) p + \hat p^2 \le 0 .$$

Its two roots are the ends of the interval (quadratic formula, then dividing numerator and denominator by 2):

$$p_\pm = \frac{\hat p + \dfrac{z^2}{2n} \pm z\sqrt{\dfrac{\hat p(1-\hat p)}{n} + \dfrac{z^2}{4n^2}}}{1 + \dfrac{z^2}{n}} .$$

The discriminant step: $(2\hat p + z^2/n)^2 - 4(1+z^2/n)\hat p^2 = 4\,(z^2/n)\,\hat p(1-\hat p) + z^4/n^2$, and
half its square root is $z\sqrt{\hat p(1-\hat p)/n + z^2/(4n^2)}$.

## Special cases used in this report

- $k = 0$: $\hat p = 0$, so $p_- = 0$ and $p_+ = \dfrac{z^2/n}{1 + z^2/n} = \dfrac{z^2}{n + z^2}$.
  For $n = 3$: $3.8415 / 6.8415 = 0.5615$.
- $k = n$: by symmetry $p_+ = 1$ and $p_- = \dfrac{n}{n + z^2}$. For $n = 3$: $3 / 6.8415 = 0.4385$.

So 3/3 only supports "at least 44%" and 0/3 only "at most 56%", and the two intervals overlap. That is the
reason every result at 3 seeds is called provisional.

"95%" is nominal. Summing the binomial probabilities exactly over a grid of $p$ from 0.001 to 0.999, the
interval covers the true $p$ with probability between 0.83 and 1.00 at $n = 3$ and at $n = 5$,
and is below 0.95 for about 4 in 10 values of $p$ (`tests/test_stats.py`).

## The other interval in this repository

The fresh-seed check in Experiment 2 uses a percentile bootstrap over seeds on the paired score differences
(`agent_runs.sealed_loop.paired_bootstrap`). It is a standard resampling procedure, not derived here; a test
compares its half-width with $1.96\, s/\sqrt{n}$ on normal data.
