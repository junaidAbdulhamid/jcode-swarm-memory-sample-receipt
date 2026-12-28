# Jcode swarm memory sample receipt

Independent synthetic offline prototype inspired by [Jcode](https://jcode.sh/), a Rust coding-agent harness built for parallel agent sessions. Its [repository](https://github.com/1jehuang/jcode) documents a December 20, 2026 scripted memory benchmark using proportional set size (PSS), a measurement that attributes a share of shared memory to each process. This project uses fictitious pre-sampled PSS values, not the company's measurements, product API, or runtime.

## Run

Python 3.9+ standard library, no services or dependencies.

```sh
python -B -m unittest -v
python -B main.py demo.json
```

In the synthetic demo, three processes (one daemon, two workers) have two complete sample cohorts. Their concurrent totals are 135 and 150 MiB. Summing their independent per-process maxima instead yields 205 MiB, which was never observed at one simultaneous sample. The declared budget is 160 MiB. A third cohort is missing worker B, so the result is HOLD despite both complete samples being below budget. A missing sample is not implicitly zero.

## Contract

Supply a budget in KiB and a nonempty list of uniquely numbered snapshots (ticks). Each snapshot has a declared expected process roster and per-process PSS samples in integer KiB. IDs must identify process incarnations, not merely reusable OS PIDs. The data producer is responsible for sampling one common cohort and declaring its complete active roster.

Exact duplicate sample observations are counted once. Conflicting observations for a process in one tick make the manifest invalid. A missing or unexpected process makes its cohort incomplete; its total is not computed. The receipt reports the maximum PSS total across complete sample cohorts separately from the sum of each process's independent maximum across those cohorts.

Exit 0 SAMPLED_WITHIN_BUDGET, 1 HOLD if any incomplete cohort or OVER_BUDGET if a complete-only window contains a sampled total above budget, 2 malformed input. A HOLD still reports any sampled budget exceedance from complete cohorts.

## Limitations

No actual processes are inspected. This is a synthetic analysis of provided observations, not a Jcode integration, benchmark result, or product-gap claim. PSS estimates an attributable portion of resident memory; it is not all system RAM, peak RSS, GPU usage, or cgroup memory. A sum across samples from different times is intentionally distinguished from sampled concurrent totals. Even complete samples cannot detect peaks between sample times or missing processes outside the supplied roster, so the result is never a claim of continuous memory safety. Process exit/reuse and shared-memory changes need reliable upstream identity and sampling.

Sources checked Dec 28, 2026: [YC S26 profile](https://www.ycombinator.com/companies/jcode), [official site and dated changelog](https://jcode.sh/), [OSS repository](https://github.com/1jehuang/jcode).
