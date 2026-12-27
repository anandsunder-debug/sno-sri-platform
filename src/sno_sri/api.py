from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import Any
import os
from .sri_load import analyze_sri_load
from .adaptive_blindness import graph_energy, edge_upgrade
from .evidence import create_receipt
from .errors import ContractError
from .prometheus import scrape_prometheus, query_prometheus, discover_targets, discover_metric_names
from .experiments import run_matched_budget_experiment
from .topology import create_topology_snapshot
from .evidence_gates import evaluate_evidence_gate
from .benchmark import run_e3_benchmark

app=FastAPI(title="SNO-SRI Research Platform",version="0.2.0",description="Read-only research analysis. No production actuation.")

class SRIRequest(BaseModel):
    coupling:list[list[float]]
    local_overload:list[float]
    propagated_input:list[float]
    alpha:float=1.0
    retry_factor:list[float]|None=None
    loss_q:float|None=None

class BlindnessRequest(BaseModel):
    weights:list[list[float]]
    sigma:float=1.0
    visible_nodes:list[int]
    stability_factor:float=1.0

class E3BenchmarkRequest(BaseModel):
    repetitions:int=30
    budget:float=0.25
    seed:int=20261227
    visibility_fraction:float=0.6
    bootstrap_draws:int=2000

class EvidenceGateRequest(BaseModel):
    stage:str
    package:dict[str,Any]

class ReceiptRequest(BaseModel):
    payload:dict[str,Any]
    evidence_stage:str="E1"

class UpgradeRequest(BlindnessRequest):
    a:int
    b:int
    delta:float

class TelemetryQueryRequest(BaseModel):
    queries:list[str]

class TopologySnapshotRequest(BaseModel):
    service_ids:list[str]
    edges:list[dict[str,Any]]
    source:str
    provenance:dict[str,Any]
    schema_version:str="1.0.0"
    observed_at:str|None=None

class ExperimentRequest(BaseModel):
    weights:list[list[float]]
    visible_nodes:list[int]
    budget:float=0.5
    repetitions:int=100
    seed:int=7

@app.get("/health")
def health():
    return {"status":"ok","version":"0.2.0","authority":"VIEW_ONLY"}

@app.post("/v1/sri-load/analyze")
def sri_load(req:SRIRequest):
    try:
        return analyze_sri_load(req.coupling,req.local_overload,req.propagated_input,alpha=req.alpha,retry_factor=req.retry_factor,loss_q=req.loss_q)
    except ContractError as exc:
        raise HTTPException(422,str(exc)) from exc

@app.post("/v1/adaptive-blindness/analyze")
def blindness(req:BlindnessRequest):
    try:
        return graph_energy(req.weights,sigma=req.sigma,visible_nodes=req.visible_nodes,stability_factor=req.stability_factor)
    except ContractError as exc:
        raise HTTPException(422,str(exc)) from exc

@app.post("/v1/adaptive-blindness/upgrade")
def upgrade(req:UpgradeRequest):
    try:
        return edge_upgrade(req.weights,req.a,req.b,req.delta,sigma=req.sigma,visible_nodes=req.visible_nodes)
    except ContractError as exc:
        raise HTTPException(422,str(exc)) from exc

@app.post("/v1/benchmarks/e3/run")
def e3_benchmark(req:E3BenchmarkRequest):
    try:
        return run_e3_benchmark(repetitions=req.repetitions,budget=req.budget,seed=req.seed,
            visibility_fraction=req.visibility_fraction,bootstrap_draws=req.bootstrap_draws)
    except ContractError as exc:
        raise HTTPException(422,str(exc)) from exc

@app.post("/v1/evidence/gate")
def evidence_gate(req:EvidenceGateRequest):
    try:
        return evaluate_evidence_gate(req.stage,req.package)
    except ContractError as exc:
        raise HTTPException(422,str(exc)) from exc

@app.post("/v1/evidence/receipt")
def receipt(req:ReceiptRequest):
    try:
        return create_receipt(req.payload,evidence_stage=req.evidence_stage,authority="NO_AUTHORITY")
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc

@app.get("/v1/telemetry/prometheus")
def prometheus_snapshot():
    url=os.getenv("PROMETHEUS_URL")
    if not url:
        raise HTTPException(503,"PROMETHEUS_URL is not configured")
    try:
        return scrape_prometheus(url)
    except (ValueError,RuntimeError) as exc:
        raise HTTPException(502,str(exc)) from exc

@app.get("/v1/telemetry/prometheus/targets")
def prometheus_targets():
    url=os.getenv("PROMETHEUS_URL")
    if not url:
        raise HTTPException(503,"PROMETHEUS_URL is not configured")
    try:
        return discover_targets(url)
    except (ValueError,RuntimeError) as exc:
        raise HTTPException(502,str(exc)) from exc

@app.get("/v1/telemetry/prometheus/metrics")
def prometheus_metric_names():
    url=os.getenv("PROMETHEUS_URL")
    if not url:
        raise HTTPException(503,"PROMETHEUS_URL is not configured")
    try:
        return discover_metric_names(url)
    except (ValueError,RuntimeError) as exc:
        raise HTTPException(502,str(exc)) from exc

@app.post("/v1/telemetry/prometheus/query")
def prometheus_queries(req:TelemetryQueryRequest):
    if not req.queries or len(req.queries)>20:
        raise HTTPException(422,"queries must contain between 1 and 20 PromQL expressions")
    url=os.getenv("PROMETHEUS_URL")
    if not url:
        raise HTTPException(503,"PROMETHEUS_URL is not configured")
    results=[]
    try:
        for query in req.queries:
            results.append(query_prometheus(url,query))
    except (ValueError,RuntimeError) as exc:
        raise HTTPException(502,str(exc)) from exc
    return {"source":"prometheus_http_api","results":results,"authority":"VIEW_ONLY",
            "sri_mapping":"NOT_INFERRED; supply versioned coupling, local_overload and propagated_input explicitly"}

@app.post("/v1/topology/snapshots")
def topology_snapshot(req:TopologySnapshotRequest):
    try:
        return create_topology_snapshot(req.service_ids,req.edges,source=req.source,
            provenance=req.provenance,version=req.schema_version,observed_at=req.observed_at)
    except ContractError as exc:
        raise HTTPException(422,str(exc)) from exc

@app.post("/v1/experiments/matched-budget")
def matched_budget(req:ExperimentRequest):
    try:
        return run_matched_budget_experiment(req.weights,visible_nodes=req.visible_nodes,
            budget=req.budget,repetitions=req.repetitions,seed=req.seed)
    except ContractError as exc:
        raise HTTPException(422,str(exc)) from exc

@app.get("/dashboard",response_class=HTMLResponse)
def dashboard():
    return HTMLResponse("""<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>SNO–SRI Control Room</title>
<style>body{font:16px system-ui;margin:2rem auto;max-width:900px;padding:0 1rem;background:#101820;color:#eef}section{background:#1b2935;padding:1rem;border-radius:12px;margin:1rem 0}button{padding:.7rem 1rem;border:0;border-radius:8px}pre{white-space:pre-wrap;overflow-wrap:anywhere}small{color:#b9c5ce}</style></head>
<body><h1>SNO–SRI Observer Dashboard</h1><small>Read-only telemetry view · no automated actuation</small>
<section><h2>Prometheus target</h2><p id="status">Waiting for refresh…</p><button onclick="refresh()">Refresh telemetry</button><pre id="metrics"></pre></section>
<section><h2>API health</h2><pre id="health">Loading…</pre></section>
<script>async function refresh(){const s=document.getElementById('status'),m=document.getElementById('metrics');try{const r=await fetch('/v1/telemetry/prometheus');const d=await r.json();if(!r.ok)throw Error(d.detail||r.status);s.textContent='Scrape successful · '+d.sample_count+' samples';m.textContent=JSON.stringify(d.samples,null,2)}catch(e){s.textContent='Telemetry unavailable: '+e.message;m.textContent='Configure PROMETHEUS_URL and ensure the Prometheus HTTP API is reachable.'}}fetch('/health').then(r=>r.json()).then(d=>document.getElementById('health').textContent=JSON.stringify(d,null,2));refresh();</script></body></html>""")
