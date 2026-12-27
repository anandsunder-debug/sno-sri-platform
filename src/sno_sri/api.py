from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Any
from .sri_load import analyze_sri_load
from .adaptive_blindness import graph_energy, edge_upgrade
from .evidence import create_receipt
from .errors import ContractError

app=FastAPI(title="SNO-SRI Research Platform",version="0.1.0",description="Read-only research analysis. No production actuation.")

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

class ReceiptRequest(BaseModel):
    payload:dict[str,Any]
    evidence_stage:str="E1"

class UpgradeRequest(BlindnessRequest):
    a:int
    b:int
    delta:float

@app.get("/health")
def health():
    return {"status":"ok","version":"0.1.0","authority":"VIEW_ONLY"}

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

@app.post("/v1/evidence/receipt")
def receipt(req:ReceiptRequest):
    try:
        return create_receipt(req.payload,evidence_stage=req.evidence_stage,authority="NO_AUTHORITY")
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
