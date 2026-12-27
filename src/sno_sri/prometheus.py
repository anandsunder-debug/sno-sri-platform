"""Read-only Prometheus HTTP API adapter with bounded discovery."""
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from urllib.parse import urlencode
import math, re, time, json

_SAMPLE = re.compile(r'^(?P<name>[a-zA-Z_:][a-zA-Z0-9_:]*)(?:\\{(?P<labels>.*)\\})?\\s+(?P<value>\\S+)(?:\\s+\\d+)?$')
_LABEL = re.compile(r'([a-zA-Z_][a-zA-Z0-9_]*)="((?:\\\\.|[^"])*)"')


def _get_json(url, *, timeout_seconds=5.0):
    req = Request(url, headers={"Accept": "application/json"})
    try:
        with urlopen(req, timeout=timeout_seconds) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (URLError, HTTPError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Prometheus request failed: {exc}") from exc
    if not isinstance(payload, dict) or payload.get("status") != "success":
        raise RuntimeError("Prometheus returned a non-success response")
    return payload.get("data", {})

def _base_url(base_url):
    if not isinstance(base_url, str) or not base_url.startswith(("http://", "https://")):
        raise ValueError("Prometheus URL must be an explicit http(s) URL")
    return base_url.rstrip("/")

def parse_exposition(text):
    """Parse Prometheus text samples; reject non-finite numeric samples."""
    if not isinstance(text, str):
        raise TypeError("Prometheus exposition must be text")
    samples = []
    for line_no, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = _SAMPLE.match(line)
        if not match:
            continue
        raw_value = match.group("value")
        try:
            value = float(raw_value)
        except ValueError:
            continue
        if not math.isfinite(value):
            raise ValueError(f"nonfinite Prometheus sample at line {line_no}")
        labels = {}
        label_text = match.group("labels")
        if label_text:
            for label_match in _LABEL.finditer(label_text):
                raw = label_match.group(2)
                labels[label_match.group(1)] = (raw.replace(r'\\\\', r'\\')
                                                     .replace(r'\\"', '"')
                                                     .replace(r'\\n', "\\n"))
        samples.append({"name": match.group("name"), "labels": labels, "value": value})
    return samples


def query_prometheus(base_url, query, *, timeout_seconds=5.0, max_samples=20000):
    base = _base_url(base_url)
    if not isinstance(query,str) or not query.strip() or len(query)>4096:
        raise ValueError("PromQL query must be a nonempty string of at most 4096 characters")
    data = _get_json(base+"/api/v1/query?"+urlencode({"query":query}), timeout_seconds=timeout_seconds)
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

def discover_targets(base_url, *, timeout_seconds=5.0, max_targets=5000):
    """Return bounded active/dropped target inventory without exposing scrape URLs."""
    base = _base_url(base_url)
    data = _get_json(base+"/api/v1/targets?state=any", timeout_seconds=timeout_seconds)
    active = data.get("activeTargets", [])
    dropped = data.get("droppedTargets", [])
    if len(active)+len(dropped) > max_targets:
        raise RuntimeError("Prometheus target limit exceeded")
    def summarize(target, state):
        return {
            "state": state,
            "scrape_pool": target.get("scrapePool"),
            "scrape_url_host": (target.get("scrapeUrl", "").split("/")[2]
                                if "://" in target.get("scrapeUrl", "") else None),
            "labels": target.get("labels", {}),
            "discovered_labels": target.get("discoveredLabels", {}),
            "health": target.get("health"),
            "last_scrape": target.get("lastScrape"),
            "last_error": target.get("lastError") or None,
        }
    targets = [summarize(t, "active") for t in active]
    targets.extend(summarize(t, "dropped") for t in dropped)
    health_counts = {}
    for target in targets:
        key = target.get("health") or target["state"]
        health_counts[key] = health_counts.get(key, 0) + 1
    return {"source":"prometheus_http_api", "targets":targets,
            "active_count":len(active), "dropped_count":len(dropped),
            "health_counts":health_counts, "authority":"VIEW_ONLY",
            "inventory_note":"Target inventory only; it does not establish service dependencies."}

def discover_metric_names(base_url, *, timeout_seconds=5.0, max_metrics=20000):
    """Return metric-name inventory from Prometheus label values API."""
    base = _base_url(base_url)
    data = _get_json(base+"/api/v1/label/__name__/values", timeout_seconds=timeout_seconds)
    names = data.get("values", [])
    if len(names) > max_metrics:
        raise RuntimeError("Prometheus metric-name limit exceeded")
    return {"source":"prometheus_http_api", "metric_count":len(names),
            "metric_names":sorted(str(name) for name in names),
            "authority":"VIEW_ONLY",
            "inventory_note":"Metric names only; labels, units and semantics require separate validation."}

def scrape_prometheus(base_url, *, timeout_seconds=5.0, max_samples=20000):
    result=query_prometheus(base_url,"up",timeout_seconds=timeout_seconds,max_samples=max_samples)
    result["samples"]=[{"name":"up",**sample} for sample in result["samples"]]
    return result
