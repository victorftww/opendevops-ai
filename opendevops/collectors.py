import json
import os
import re
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SECRET = re.compile(r'(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+|((?:api[_-]?key|token|password|secret|authorization)\s*[=:]\s*)[^\s,;]+|\bsk-[A-Za-z0-9_-]{8,}|\b\d{7,12}:[A-Za-z0-9_-]{20,}')

def redact(value):
    return SECRET.sub(lambda m: (m.group(1) or m.group(2) or "") + "[REDACTED]", str(value))

def run(args, timeout=5):
    try:
        p = subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=timeout, check=False)
        return p.returncode, p.stdout, redact(p.stderr)[:250]
    except (OSError, subprocess.TimeoutExpired):
        return 127, "", "Command unavailable or timed out"

def read(path):
    try:
        return Path(path).read_text()
    except OSError:
        return ""

def cpu_counters():
    row = read("/proc/stat").splitlines()
    try:
        v = [int(x) for x in row[0].split()[1:9]]
        return sum(v), v[3] + v[4]
    except (IndexError, ValueError):
        return None

def percent(used, total):
    return round(used / total * 100, 1) if total > 0 else None

def metrics():
    a = cpu_counters()
    time.sleep(.15)
    b = cpu_counters()
    cpu = None if not a or not b else percent((b[0]-a[0])-(b[1]-a[1]), b[0]-a[0])
    mem = {}
    for line in read("/proc/meminfo").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].isdigit():
            mem[parts[0].rstrip(":")] = int(parts[1])*1024
    total = mem.get("MemTotal", 0)
    available = mem.get("MemAvailable")
    used = max(0, total-available) if available is not None else None
    swap_total = mem.get("SwapTotal", 0)
    swap_used = max(0, swap_total-mem.get("SwapFree", 0))
    disk = shutil.disk_usage("/")
    try: uptime = int(float(read("/proc/uptime").split()[0]))
    except (IndexError, ValueError): uptime = None
    try: load = list(os.getloadavg())
    except OSError: load = []
    return {"cpu_percent":cpu,"cpu_count":os.cpu_count(),"memory_used":used,"memory_total":total or None,
            "memory_percent":percent(used,total) if used is not None else None,
            "swap_used":swap_used,"swap_total":swap_total,"disk_used":disk.used,"disk_total":disk.total,
            "disk_percent":percent(disk.used,disk.total),"uptime_seconds":uptime,"load":load}

def systemd(unit, user=False):
    args = ["systemctl"] + (["--user"] if user else [])
    rc, out, err = run(args + ["show", "--no-pager", "-p", "LoadState", "-p", "ActiveState", "-p", "SubState", "--", unit])
    kv = dict(line.split("=",1) for line in out.splitlines() if "=" in line)
    return {"name":unit,"scope":"user" if user else "system","state":kv.get("ActiveState","unknown"),
            "detail":kv.get("SubState", "unavailable"),"loaded":kv.get("LoadState","unknown"),
            "error":err if rc else ""}

def services(config):
    jobs = [(s,False) for s in config.services] + [(s,True) for s in config.user_services]
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(lambda j:systemd(*j), jobs))
    for row in rows:
        row["can_restart"] = row["scope"] == "user" and row["name"] in config.action_services
    return rows

def docker():
    rc, out, err = run(["docker","ps","-a","--format","{{json .}}"])
    if rc: return {"available":False,"error":err,"items":[]}
    items=[]
    for line in out.splitlines()[:100]:
        try:
            x=json.loads(line); items.append({"name":str(x.get("Names","")),"state":str(x.get("State","")),"detail":str(x.get("Status",""))})
        except (ValueError,TypeError): continue
    return {"available":True,"items":items}

def pm2():
    # Only invoke when explicitly enabled: pm2 may start its own daemon.
    rc, out, err = run(["pm2","jlist"])
    if rc: return {"available":False,"error":err,"items":[]}
    try:
        raw=json.loads(out)
        items=[{"name":str(x.get("name","")),"state":str(x.get("pm2_env",{}).get("status","unknown")),
                "cpu":x.get("monit",{}).get("cpu"),"memory":x.get("monit",{}).get("memory")} for x in raw[:100]]
        return {"available":True,"items":items}
    except (ValueError,TypeError,AttributeError): return {"available":False,"error":"Invalid PM2 response","items":[]}

def logs(config, unit, scope):
    if scope not in ("system","user") or unit not in (config.user_services if scope=="user" else config.services):
        raise ValueError("Service not configured")
    args=["journalctl"]+(["--user"] if scope=="user" else [])+["-u",unit,"-n","80","--no-pager","-o","short-iso"]
    rc,out,err=run(args,timeout=5)
    return {"ok":rc==0,"text":redact(out)[-24000:],"error":err}


def network_counters():
    """All visible non-loopback interfaces; virtual interfaces can double count."""
    result={}
    for line in read('/proc/net/dev').splitlines()[2:]:
        if ':' not in line: continue
        name,values=line.split(':',1); name=name.strip(); values=values.split()
        if name=='lo': continue
        try: result[name]=(int(values[0]),int(values[8]))
        except (IndexError,ValueError): continue
    return result


def network_rates(previous, current, seconds):
    pairs=[(current[k][0]-previous[k][0],current[k][1]-previous[k][1]) for k in current.keys() & previous.keys()]
    valid=[(r,t) for r,t in pairs if r>=0 and t>=0]
    if seconds < 1 or not valid:
        return {'rx_bps':None,'tx_bps':None,'interfaces':len(current)}
    return {'rx_bps':round(sum(r for r,t in valid)/seconds,1),'tx_bps':round(sum(t for r,t in valid)/seconds,1),'interfaces':len(current)}


def top_processes():
    # comm (not args or environment); CPU is lifetime average, not interval CPU.
    rc,out,_=run(['ps','-e','-o','pid=,pcpu=,rss=,comm=','--sort=-rss'],timeout=4)
    if rc: return []
    rows=[]
    for line in out.splitlines():
        try:
            pid,cpu,rss,name=line.split(None,3)
            rows.append({'pid':int(pid),'cpu_percent':float(cpu),'rss_bytes':int(rss)*1024,'name':redact(name)[:80]})
        except (ValueError,IndexError): continue
    # Return union of top 10 by CPU and memory, bounded to 20 entries.
    selected={r['pid']:r for r in rows[:10]+sorted(rows,key=lambda r:r['cpu_percent'],reverse=True)[:10]}
    return list(selected.values())
