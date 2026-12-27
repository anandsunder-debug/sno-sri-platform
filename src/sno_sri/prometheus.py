"""Read-only Prometheus exposition scraper; no alert or actuation side effects."""
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
import math, re, time

_SAMPLE = re.compile(r'^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{([^}]*)\})?\s+([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?|NaN|[+-]?Inf)(?:\s+\d+)?$')

def parse_exposition(text):
    samples=[]
    for line_no,line in enumerate(text.splitlines(),1):
        line=line.strip()
        if not line or line.startswith("#"): continue
        m=_SAMPLE.match(line)
        if not m: continue
        raw=m.group(3)
        try: value=float(raw)
        except ValueError: continue
        if not math.isfinite(value):
            raise ValueError(f"nonfinite Prometheus sample at line {line_no}")
        labels={}
        if m.group(2):
            for item in re.findall(r'([a-zA-Z_][a-zA-Z0-9_]*)="((?:\\\\.|[^"])*)"',m.group(2)):
                labels[item[0]]=bytes(item[1],"utf-8").decode("unicode_escape")
        samples.append({"name":m.group(1),"labels":labels,"value":value})
    return samples

def scrape_prometheus(base_url, *, timeout_seconds=5.0, max_samples=20000):
    if not isinstance(base_url,str) or not base_url.startswith(("http://","https://")):
        raise ValueError("Prometheus URL must be an explicit http(s) URL")
    url=base_url.rstrip("/")+"/api/v1/query?query=up"
    req=Request(url,headers={"Accept":"application/json"})
    try:
        with urlopen(req,timeout=timeout_seconds) as response:
            import json
            payload=json.loads(response.read().decode("utf-8"))
    except (URLError,HTTPError,TimeoutError) as exc:
        raise RuntimeError(f"Prometheus query failed: {exc}") from exc
    if payload.get("status")!="success":
        raise RuntimeError("Prometheus returned a non-success response")
    result=payload.get("data",{}).get("result",[])
    if len(result)>max_samples: raise RuntimeError("Prometheus sample limit exceeded")
    samples=[]
    for item in result:
        metric=item.get("metric",{})
        value=float(item.get("value",[None,"nan"])[1])
        if not math.isfinite(value): raise ValueError("Prometheus returned nonfinite value")
        samples.append({"name":"up","labels":metric,"value":value})
    return {"source":"prometheus_http_api","query":"up","scraped_at_unix":time.time(),
            "sample_count":len(samples),"samples":samples,"authority":"VIEW_ONLY"}
