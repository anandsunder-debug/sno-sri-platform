import numpy as np
from sno_sri.prometheus import parse_exposition
from sno_sri.experiments import run_matched_budget_experiment

def test_prometheus_parser_reads_samples_and_labels():
    data='# HELP up target health\nup{job="api",instance="a:9000"} 1\nup{job="worker"} 0\n'
    rows=parse_exposition(data)
    assert len(rows)==2
    assert rows[0]["labels"]["job"]=="api"
    assert rows[0]["value"]==1.0

def test_prometheus_parser_rejects_nonfinite():
    import pytest
    with pytest.raises(ValueError):
        parse_exposition('metric_name NaN\n')

def test_matched_budget_experiment_has_three_arms_and_equal_budget():
    W=[[0,1,0,0],[1,0,1,0],[0,1,0,1],[0,0,1,0]]
    result=run_matched_budget_experiment(W,visible_nodes=[0,1,2],budget=.25,repetitions=5,seed=21)
    assert set(result["summary"])=={"no_spend","targeted_equal_budget","random_equal_budget"}
    assert result["summary"]["targeted_equal_budget"]["n"]==5
    assert result["summary"]["random_equal_budget"]["n"]==5
    assert all(row["budget"] in (0.0,.25) for row in result["rows"])
    assert result["authority"]=="VIEW_ONLY"

def test_matched_budget_reproducible_for_same_seed():
    W=[[0,1,0],[1,0,1],[0,1,0]]
    a=run_matched_budget_experiment(W,visible_nodes=[0,1],repetitions=4,seed=3)
    b=run_matched_budget_experiment(W,visible_nodes=[0,1],repetitions=4,seed=3)
    assert [r["edge"] for r in a["rows"]]==[r["edge"] for r in b["rows"]]
