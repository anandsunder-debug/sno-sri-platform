# E3.2 — Controlled ablation and generalization

## Objective
Determine which E3.1 design elements contribute to performance and whether the learned policy transfers beyond its training topology/scale. This is a preregistered synthetic experiment, not a production validation.

## Frozen ancestry and separation
E3.2 is developed on `research/e3-2-ablation-generalization`, based on the E3.1 candidate branch. E3.1 source, report and CI artifact remain unchanged. E3.2 does not modify `main`.

## Training and evaluation
- Training distribution: path, cycle and 4x4 grid; 120 graph repetitions per family by default.
- Graph-level split: separate training and calibration graphs; test graphs generated from a disjoint seed stream.
- In-distribution evaluation: path, cycle, grid (16 nodes), sampled using the same graph generator and independent Uniform(0.5, 1.5) edge-weight law as E3.1 training.
- Topology out-of-distribution: Erdos–Renyi, Watts–Strogatz and Barabasi–Albert (16 nodes), with the training edge-weight law held fixed.
- Scale out-of-distribution: the same three random graph families at 24 nodes, again holding the edge-weight law fixed.
- Default evaluation: 80 independent graphs per stratum (720 total).
- All variants receive the same graph, visible-node set, random comparator edge and equal intervention budget within each replicate.
- Candidate selection sees only the induced visible subgraph; full-graph energy is evaluator-only.

## Preregistered variants
1. Full E3.1 feature set and calibrated abstention.
2. No spectral features (remove visible Laplacian eigenvalue features).
3. No effective-resistance feature.
4. Local-only feature set (degree, density, edge weight, endpoint degree and visible fraction).
5. Mean-only uncertainty (ensemble spread disabled; graph-level calibration retained).
6. No abstention (argmax predicted mean, regardless of lower bound).

The fixed random and visible-endpoint targeted policies are retained as reference comparators. E3.2 does not tune thresholds on test data.

## Outcomes
Primary: paired variant-minus-random relative full-energy reduction, reported by stratum with graph-level percentile-bootstrap 95% intervals. Secondary: mean reduction, win rate, abstention rate, and paired ablation delta versus the full model. Report each stratum separately; do not collapse topology and scale OOD into one headline score.

## Decision rules
- A variant is not declared superior merely because its point estimate is positive; its paired interval and consistency across strata must be considered.
- A feature is considered empirically useful only if removing it degrades performance on prespecified strata without an offsetting safety/abstention benefit.
- Generalization is not claimed if topology- or scale-OOD intervals cross zero or reverse materially.
- No causal interpretation: ablations identify sensitivity within this simulator and protocol only.

## Limitations
All graphs are synthetic, connected, undirected and scored by the same linear-diffusion Laplacian energy model. The test suite does not validate directed dependencies, real service telemetry, nonstationarity, operational costs, actuation safety or independent replication. Calibration is empirical and must not be described as a safety guarantee.


## Distribution-matching correction
The first CI artifact exposed a protocol mismatch: its nominal in-distribution path/cycle/grid evaluation graphs were unweighted, while the E3.1 training generator uses independent Uniform(0.5, 1.5) edge weights. Those initial results are superseded and must not be interpreted. The corrected implementation uses the exact E3.1 generator for the in-distribution strata and applies the same edge-weight law to all topology/scale-OOD graphs. The report also records each variant's calibration radius.
