import json, subprocess, shutil, os, copy, time
T="/tmp/p1a_neg"; ORIG=json.load(open("/tmp/p1a/data.json"))
def restore(): json.dump(ORIG, open(T+"/data.json","w"), indent=1, ensure_ascii=False)
def gate():
    r=subprocess.run(["node","verify_prod.js","--mode=prepush"],cwd=T,capture_output=True,text=True)
    last=[l for l in r.stdout.splitlines() if l.strip()][-1]
    return r.returncode, last
def recon():
    r=subprocess.run(["python3","/tmp/p1a/phase1a_verification/reconcile_records.py","--data=%s/data.json"%T,"--internal=%s/internal_cards.txt"%T],capture_output=True,text=True)
    return r.returncode, r.stdout.strip()
base=copy.deepcopy(ORIG["predictions"])
cases={}
# 1 missing: drop 3
d=copy.deepcopy(base); drop=d.pop(5); d.pop(50); d.pop(100); cases["missing_3_records"]=d
# 2 duplicate: repeat one
d=copy.deepcopy(base); d.append(copy.deepcopy(d[7])); cases["duplicate_one_record"]=d
# 3 unexpected: add fabricated record
d=copy.deepcopy(base); n=copy.deepcopy(d[0]); n["basename"]="zz-unregistered-card"; n["title"]="Unregistered"; d.append(n); cases["unexpected_record"]=d
# 4 altered value: change resolution of one unresolved card
d=copy.deepcopy(base)
for p in d:
    if p.get("resolution")=="unresolved":
        p["resolution"]="hit"; p["resolution_date"]="2026-12-30"; break
cases["altered_value"]=d
# 5 equal-count substitution: remove card A, add out-of-register card B
d=copy.deepcopy(base); rem=d.pop(9); n=copy.deepcopy(d[0]); n["basename"]="zz-substituted-card"; n["title"]="Substituted"; d.append(n)
cases["equal_count_substitution"]=d
out={}
for name,preds in cases.items():
    restore(); cur=json.load(open(T+"/data.json")); cur["predictions"]=preds
    json.dump(cur, open(T+"/data.json","w"), indent=1, ensure_ascii=False)
    rc,msg=gate(); r2,m2=recon()
    out[name]={"gate_rc":rc,"gate_summary":msg,"reconcile_rc":r2,"reconcile_summary":m2}
    print(name,"| gate rc",rc,"|",msg,"| reconcile rc",r2,"|",m2)
restore()
json.dump(out, open("/tmp/p1a_negtest_results.json","w"), indent=1)
