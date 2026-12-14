import datetime as dt
import json
import urllib.request
import urllib.error
from . import collectors as c


def findings(metrics, services):
    out=[]
    for key, name, warn, critical in [("cpu_percent","CPU",80,95),("memory_percent","Memory",80,95),("disk_percent","Root disk",80,90)]:
        v=metrics.get(key)
        if v is None:
            out.append({"level":"unknown","message":f"{name} measurement unavailable"})
        elif v>=warn:
            out.append({"level":"critical" if v>=critical else "warning","message":f"{name}: {v}% — investigate sustained utilization"})
    for s in services:
        if s["state"]!="active":
            out.append({"level":"critical" if s["state"]=="failed" else "warning" if s["state"]=="inactive" else "unknown",
                        "message":f"{s['scope']} unit {s['name']}: {s['state']} ({s['loaded']})"})
    if not out:
        out.append({"level":"ok","message":"No threshold violations in this snapshot; this is not a health guarantee."})
    return out

def snapshot(config):
    m=c.metrics(); s=c.services(config)
    return {"timestamp":dt.datetime.now(dt.timezone.utc).isoformat(),"metrics":m,"services":s,
            "docker":c.docker() if config.docker else {"enabled":False,"items":[]},
            "pm2":c.pm2() if config.pm2 else {"enabled":False,"items":[]},"findings":findings(m,s),
            "ai_enabled":bool(config.ai_model and config.ai_key and config.token),"auth_enabled":bool(config.token)}

def _state(value, allowed):
    return value if isinstance(value, str) and value in allowed else "unknown"

def sanitized(snapshot):
    # Never include hostnames, environment, command outputs, logs, or literal service names.
    return {"metrics":snapshot["metrics"],"services":[{"id":f"service-{i+1}","scope":_state(s["scope"], {"system","user"}),"state":_state(s["state"], {"active","inactive","failed","activating","deactivating","reloading","maintenance","refreshing"}),"loaded":_state(s["loaded"], {"loaded","not-found","masked","error","bad-setting","stub","merged"})} for i,s in enumerate(snapshot["services"])],
            "container_states":[_state(x.get("state"), {"created","running","paused","restarting","removing","exited","dead"}) for x in snapshot["docker"]["items"]],"pm2_states":[_state(x.get("state"), {"online","stopping","stopped","launching","errored","one-launch-status","waiting restart"}) for x in snapshot["pm2"]["items"]]}

def prompt(s):
    return ("Review this anonymized Linux server snapshot. Explain observations, uncertainty, likely causes, and safe read-only diagnostic next steps. Do not assume root access. Do not request secrets or recommend automatic destructive changes. Respond in the language requested by the operator.\n\n"+json.dumps(sanitized(s),indent=2))

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "Redirect rejected", headers, fp)

def ai_diagnose(config, s, language="en"):
    if not config.ai_model or not config.ai_key or not config.token:
        raise ValueError("Configure ai_model, OPENAI_API_KEY and OPENDEVOPS_TOKEN first")
    body=json.dumps({"model":config.ai_model,"input":prompt(s)+"\nLanguage: "+("Portuguese (Brazil)" if language=="pt" else "English"),"max_output_tokens":1200,"store":False}).encode()
    req=urllib.request.Request("https://api.openai.com/v1/responses",data=body,headers={"Authorization":"Bearer "+config.ai_key,"Content-Type":"application/json"},method="POST")
    try:
        with urllib.request.build_opener(_NoRedirect()).open(req,timeout=45) as resp:
            result=json.loads(resp.read(1024*1024))
    except (OSError,ValueError) as exc:
        raise RuntimeError("AI request failed; check model access, billing and connectivity") from exc
    answer="\n".join(p.get("text","") for item in result.get("output",[]) if item.get("type")=="message" for p in item.get("content",[]) if p.get("type")=="output_text")
    if not answer: raise RuntimeError("No text returned by the configured model")
    return {"text":answer,"model":config.ai_model,"usage":result.get("usage",{})}
