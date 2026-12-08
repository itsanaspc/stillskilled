# Experimental retention model

The Phase 5 model `exponential-v1` uses `R(t) = 100 × 2^(-t/H)`. Elapsed time `t` is the exact UTC time difference in 24-hour days, including fractional days. The initial half-life `H` is 60 days for every skill. A shared 60-day value gives an understandable local planning window and avoids assuming skill-specific decay rates without data. It is an uncalibrated product assumption.

An index of 100 means zero elapsed time at the current baseline. It is independent of the measured score. At the default half-life, the index is 50 after 60 days and 25 after 120 days. Practice history is contextual and does not modify the index. The engine rejects naive time inputs and baselines in the future. Current reads exclude future observations. The deterministic decimal calculation rounds to two places, half up, and stays between 0 and 100. Configured half-life must be a whole number from 1 to 3650 days.

| Illustrative risk | Rounded index with the initial configuration |
| --- | --- |
| Low | 80 to 100 |
| Moderate | 60 to below 80 |
| High | 40 to below 60 |
| Critical | Below 40 |
| Unknown | No qualifying baseline |

The thresholds are strictly ordered configurable integers. The initial cutoffs split the 0–100 scale into simple planning bands and have no empirical interpretation. Historical snapshots record the algorithm, configuration version, parameters, calculation instant and qualifying baseline. Model changes require a new configuration. Versions are append-only, with the newest configuration applied to new live estimates and captures.

Forecasts evaluate the same rule after 7, 30 and 90 days. They assume no new qualifying assessment and unchanged parameters. A crossing date is the UTC date of the first whole elapsed day since the baseline whose rounded index is strictly below the threshold. Unknown estimates have empty forecasts and crossings. The model provides scenario projections and planning signals with no confidence interval or calibrated probability. It models a time assumption and cannot measure memory loss.
