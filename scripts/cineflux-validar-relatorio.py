"""Check recorded evidence; does not inspect a video or approve it on its own."""
import argparse,json,sys
from pathlib import Path
FIELDS=("original","rights","briefing","technical","visual","audio","proof","revision","approval")
def check(report):
    fail=[]; pending=[]
    for field in FIELDS:
        value=report.get(field,{})
        if not isinstance(value,dict): value={}
        status=value.get("status")
        evidence=value.get("evidence","")
        if status=="fail":fail.append(field)
        elif status=="na" and field=="revision" and isinstance(evidence,str) and evidence.strip():pass
        elif status!="pass" or not isinstance(evidence,str) or not evidence.strip():pending.append(field)
    return {"status":"REVISAR" if fail else "PENDENTE" if pending else "REGISTRO_COMPLETO","blockers":fail,"pending":pending}
def selftest():
    ok={k:{"status":"pass","evidence":"observed test fixture"} for k in FIELDS}
    assert check(ok)["status"]=="REGISTRO_COMPLETO"
    assert check({})["status"]=="PENDENTE"
    assert check({**ok,"audio":{"status":"pass"}})["status"]=="PENDENTE"
    assert check({**ok,"proof":{"status":"fail","evidence":"not shown"}})["status"]=="REVISAR"
    assert check({**ok,"revision":{"status":"na","evidence":"no manual edits"}})["status"]=="REGISTRO_COMPLETO"
    assert check({**ok,"approval":{"status":"na","evidence":"not requested"}})["status"]=="PENDENTE"
    assert check({**ok,"rights":{"status":"fail","evidence":"missing rights"},"visual":{}})["status"]=="REVISAR"
    print("7/7 report-contract tests; synthetic only")
def main():
    p=argparse.ArgumentParser(description=__doc__,epilog="JSON: each of "+", ".join(FIELDS)+" = {status: pass/fail/na, evidence: observation}; na only for revision without manual edit. Record explicit approval; complete evidence is not automatic quality approval.")
    p.add_argument("report",type=Path,nargs="?");p.add_argument("--selftest",action="store_true");a=p.parse_args()
    if a.selftest:selftest();return 0
    if not a.report:p.error("report required")
    r=check(json.loads(a.report.read_text(encoding="utf-8-sig")));print(json.dumps(r,ensure_ascii=False))
    return 0 if r["status"]=="REGISTRO_COMPLETO" else 2
if __name__=="__main__":sys.exit(main())
