"""Read-only Prometheus HTTP API adapter with explicit PromQL queries."""
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from urllib.parse import urlencode
import math, re, time, json

_SAMPLE = re.compile(r'^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{([^}]*)\})?\s+([-+]?(?:\d+(?:[.]\d*)?|[.]\d+)(?:[eE][-+]?\d+)?|NaN|[+-]?Inf)(?:\s+\d+)?

def parse_exposition(text):
    samples=[]
    for line_no,line in enumerate(text.splitlines(),1):
        line=line.strip()
        if not line or line.startswith("#"): continue
        m=_SAMPLE.match(line)
        if not m: continue
        value=float(m.group(3))
        if not math.isfinite(value):
            raise ValueError(f"nonfinite Prometheus sample at line {line_no}")
        labels={}
        if m.group(2):
            for item in re.findall(r'([a-zA-Z_][a-zA-Z0-9_]*)="((?:\\.|[^"])*)"',m.group(2)):
                labels[item[0]]=item[1].replace(r'\\"','"').replace(r'\\\\','\\')
        samples.append({"name":m.group(1),"labels":labels,"value":value})
    return samples

def query_prometheus(base_url, query, *, timeout_seconds=5.0, max_samples=20000):
    if not isinstance(base_url,str) or not base_url.startswith(("http://","https://")):
        raise ValueError("Prometheus URL must be an explicit http(s) URL")
    if not isinstance(query,str) or not query.strip() or len(query)>4096:
        raise ValueError("PromQL query must be a nonempty string of at most 4096 characters")
    url=base_url.rstrip("/")+"/api/v1/query?"+urlencode({"query":query})
    req=Request(url,headers={"Accept":"application/json"})
    try:
        with urlopen(req,timeout=timeout_seconds) as response:
            payload=json.loads(response.read().decode("utf-8"))
    except (URLError,HTTPError,TimeoutError) as exc:
        raise RuntimeError(f"Prometheus query failed: {exc}") from exc
    if payload.get("status")!="success":
        raise RuntimeError("Prometheus returned a non-success response")
    data=payload.get("data",{})
    if data.get("resultType")!="vector":
        raise RuntimeError("Prometheus query must return an instant vector")
    result=data.get("result",[])
    if len(result)>max_samples: raise RuntimeError("Prometheus sample limit exceeded")
    samples=[]
    for item in result:
        metric=item.get("metric",{})
        pair=item.get("value",[])
        if len(pair)<2: raise ValueError("Prometheus sample has no value")
        value=float(pair[1])
        if not math.isfinite(value): raise ValueError("Prometheus returned nonfinite value")
        samples.append({"labels":metric,"value":value})
    return {"source":"prometheus_http_api","query":query,"scraped_at_unix":time.time(),
            "sample_count":len(samples),"samples":samples,"authority":"VIEW_ONLY"}

def scrape_prometheus(base_url, *, timeout_seconds=5.0, max_samples=20000):
    result=query_prometheus(base_url,"up",timeout_seconds=timeout_seconds,max_samples=max_samples)
    result["samples"]=[{"name":"up",**sample} for sample in result["samples"]]
    return result
)

def parse_exposition(text):
    samples=[]
    for line_no,line in enumerate(text.splitlines(),1):
        line=line.strip()
        if not line or line.startswith("#"): continue
        m=_SAMPLE.match(line)
        if not m: continue
        value=float(m.group(3))
        if not math.isfinite(value):
            raise ValueError(f"nonfinite Prometheus sample at line {line_no}")
        labels={}
        if m.group(2):
            for item in re.findall(r'([a-zA-Z_][a-zA-Z0-9_]*)="((?:\\.|[^"])*)"',m.group(2)):
                labels[item[0]]=item[1].replace(r'\\"','"').replace(r'\\\\','\\')
        samples.append({"name":m.group(1),"labels":labels,"value":value})
    return samples

def query_prometheus(base_url, query, *, timeout_seconds=5.0, max_samples=20000):
    if not isinstance(base_url,str) or not base_url.startswith(("http://","https://")):
        raise ValueError("Prometheus URL must be an explicit http(s) URL")
    if not isinstance(query,str) or not query.strip() or len(query)>4096:
        raise ValueError("PromQL query must be a nonempty string of at most 4096 characters")
    url=base_url.rstrip("/")+"/api/v1/query?"+urlencode({"query":query})
    req=Request(url,headers={"Accept":"application/json"})
    try:
        with urlopen(req,timeout=timeout_seconds) as response:
            payload=json.loads(response.read().decode("utf-8"))
    except (URLError,HTTPError,TimeoutError) as exc:
        raise RuntimeError(f"Prometheus query failed: {exc}") from exc
    if payload.get("status")!="success":
        raise RuntimeError("Prometheus returned a non-success response")
    data=payload.get("data",{})
    if data.get("resultType")!="vector":
        raise RuntimeError("Prometheus query must return an instant vector")
    result=data.get("result",[])
    if len(result)>max_samples: raise RuntimeError("Prometheus sample limit exceeded")
    samples=[]
    for item in result:
        metric=item.get("metric",{})
        pair=item.get("value",[])
        if len(pair)<2: raise ValueError("Prometheus sample has no value")
        value=float(pair[1])
        if not math.isfinite(value): raise ValueError("Prometheus returned nonfinite value")
        samples.append({"labels":metric,"value":value})
    return {"source":"prometheus_http_api","query":query,"scraped_at_unix":time.time(),
            "sample_count":len(samples),"samples":samples,"authority":"VIEW_ONLY"}

def scrape_prometheus(base_url, *, timeout_seconds=5.0, max_samples=20000):
    result=query_prometheus(base_url,"up",timeout_seconds=timeout_seconds,max_samples=max_samples)
    result["samples"]=[{"name":"up",**sample} for sample in result["samples"]]
    return result
