import argparse
import csv
import json
import platform
import random
import statistics
import sys
from pathlib import Path
from datetime import datetime, timezone
import cryptography
from yao_gc import run

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--bits",nargs="+",type=int,default=[8,16,32,64])
    p.add_argument("--repeats",type=int,default=3)
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--out",default="results/local")
    args=p.parse_args()
    if args.repeats<1: p.error("repeats must be positive")
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    rng=random.Random(args.seed)
    rows=[]
    for n in args.bits:
        for i in range(args.repeats):
            x,y=rng.randrange(1<<n),rng.randrange(1<<n)
            if i%3==0: y=x
            elif i%3==1: x,y=max(x,y),min(x,y)
            else: x,y=min(x,y),max(x,y)
            r=run(x,y,n)
            r.update({"trial":i+1,"x":x,"y":y,"expected":int(x>y),"correct":r["result"]==int(x>y)})
            print(f"{n} bits trial {i+1}: {r['wall_ms']:.1f} ms, {r['payload_bytes']} bytes, correct={r['correct']}",flush=True)
            rows.append(r)
            if not r["correct"]: raise RuntimeError("Incorrect output")
    with (out/"trials.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    summary=[]
    for n in args.bits:
        g=[r for r in rows if r["bits"]==n]
        s={"bits":n,"trials":len(g),"accuracy":sum(r["correct"] for r in g)/len(g)}
        for k in ["wall_ms","garble_ms","eval_ms","alice_ot_ms","bob_ot_ms","payload_bytes"]:
            s[k+"_mean"]=statistics.mean(r[k] for r in g)
            s[k+"_std"]=statistics.stdev(r[k] for r in g) if len(g)>1 else 0
        summary.append(s)
    with (out/"summary.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(summary[0]));w.writeheader();w.writerows(summary)
    cpu=platform.processor()
    if Path("/proc/cpuinfo").exists():
        cpu=next((line.split(":",1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("model name")),cpu)
    (out/"environment.json").write_text(json.dumps({"utc":datetime.now(timezone.utc).isoformat(),"platform":platform.platform(),"cpu":cpu,"python":sys.version,"cryptography":cryptography.__version__,"seed":args.seed,"bits":args.bits,"repeats":args.repeats,"note":"Local runner; not Huawei ECS unless run there and documented separately. Seed controls synthetic inputs only; secrets are fresh."},indent=2))
if __name__=="__main__":
    main()
