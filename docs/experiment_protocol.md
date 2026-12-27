# Controlled experiment protocol v1

## Question
Under a fixed graph and equal edge-upgrade budget, does a predeclared visibility-aware edge-selection rule reduce full-graph energy more than random allocation and no-spend controls?

## Arms
1. No-spend: unchanged graph.
2. Targeted equal-budget: add the same positive weight budget to one edge selected by the preregistered visible-node energy rule.
3. Random equal-budget: add the same budget to an existing edge sampled uniformly from the eligible edge set.

## Controls and reporting
- Fix graph, visible-node set, budget, seed, eligible-edge set, and repetitions before execution.
- Report each arm, per-replicate outcomes, mean and standard deviation.
- Keep budget equal across intervention arms.
- Run multiple independent seeds before interpreting sensitivity.
- Do not select the best seed or omit unfavorable replicates.
- Include no-spend and random-spend controls in every report.
- Separate visible-energy reduction from full-graph energy reduction and coverage change.

## Interpretation
The targeted selection rule is an experimental heuristic based on visible node energies, not a validated SNO intervention. Synthetic results are E2 internal demonstrations only. They do not establish causality, production benefit, or transfer to directed/nonlinear service systems. A stronger claim requires preregistration, held-out graph families, independent replication and domain-realistic failure modes.
