"""CineFlux local Studio: explicit editable revisions, no regeneration from job metadata."""
from pathlib import Path
import argparse, hashlib, json, os, re, shutil, subprocess, sys
ROOT=Path(__file__).resolve().parent.parent
WORK=(ROOT/"work").resolve()
def workpath(path):
    p=Path(path)
    p=(ROOT/p).resolve() if not p.is_absolute() else p.resolve()
    if not p.is_relative_to(WORK): raise ValueError("Studio trabalha apenas dentro de work/")
    return p
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def cli():
    chosen=Path(os.environ.get("CINEFLUX_NODE") or ROOT/"runtime/node-v22.23.5-win-x64/node.exe")
    if not chosen.is_file(): raise ValueError("Node local ausente; execute setup ou carregue cineflux-env.ps1")
    if subprocess.check_output([str(chosen),"--version"],text=True).strip()!="v22.23.5":raise ValueError("Node incompatível")
    entry=ROOT/"node_modules/hyperframes/bin/hyperframes.mjs"
    if not entry.is_file():raise ValueError("HyperFrames local ausente")
    pkg=json.loads((entry.parent.parent/"package.json").read_text(encoding="utf-8"))
    if pkg["version"]!="0.9.13":raise ValueError("HyperFrames incompatível")
    return [str(chosen),str(entry)]
def project(path):
    p=workpath(path)
    if not (p/"index.html").is_file():raise ValueError("Composição sem index.html")
    return p
def media_signature(p):
    s=(p/"index.html").read_text(encoding="utf-8")
    return re.findall(r"<(?:video|audio)\b[^>]*>",s,flags=re.I)
def snapshot(src,dst):
    source=project(src);dest=workpath(dst)
    if dest.exists() or dest.is_relative_to(source):raise ValueError("Nova revisão deve ser independente e inexistente")
    # Copy local composition files; no previews, log or rendered files.
    for rel in ("assets","compositions"):
        f=source/rel
        if f.exists():
            for item in f.rglob("*"):
                if item.is_symlink(): raise ValueError("Asset com link simbólico; revise a composição")
    dest.mkdir(parents=True)
    for rel in ("index.html","hyperframes.json","DESIGN.md"):
        f=source/rel
        if f.is_file():shutil.copy2(f,dest/rel)
    for rel in ("assets","compositions"):
        f=source/rel
        if f.is_dir():shutil.copytree(f,dest/rel)
    before,after=sha(source/"index.html"),sha(dest/"index.html")
    if before!=after:raise ValueError("HTML da revisão diverge da origem")
    data={"source":str(source.relative_to(ROOT)),"revision":str(dest.relative_to(ROOT)),"index_sha256":after,"media_signature":media_signature(dest),"canonical":"index.html","note":"Preserve manual timeline; never regenerate from stale job.json"}
    (dest/"studio-revision.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    return data
def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="mode",required=True)
    a=sub.add_parser("snapshot");a.add_argument("--source",required=True);a.add_argument("--revision",required=True)
    a=sub.add_parser("preview");a.add_argument("--project",required=True);a.add_argument("--port",type=int,default=3917)
    a=sub.add_parser("stop");a.add_argument("--project",required=True)
    a=sub.add_parser("render");a.add_argument("--project",required=True);a.add_argument("--output",required=True);a.add_argument("--start",type=float);a.add_argument("--end",type=float);a.add_argument("--quality",choices=["draft","looks","delivery"],default="draft");a.add_argument("--approved-revision-sha")
    x=p.parse_args()
    if x.mode=="snapshot":print(json.dumps(snapshot(x.source,x.revision),ensure_ascii=False,indent=2));return
    d=project(x.project);c=cli()
    if x.mode=="preview":
        if not 1024<=x.port<=65535:raise ValueError("Porta fora do intervalo")
        subprocess.run(c+["preview",str(d),"--port",str(x.port),"--background","--no-open"],check=True)
        print(f"http://localhost:{x.port}/#project/{d.name}");return
    if x.mode=="stop":
        subprocess.run(c+["preview",str(d),"--stop"],check=True);return
    out=workpath(x.output)
    if out.exists() or out.suffix.lower()!=".mp4":raise ValueError("Informe arquivo MP4 novo em work/")
    if x.start is not None and x.start<0 or x.end is not None and x.end<=(x.start or 0):raise ValueError("Intervalo inválido")
    before=sha(d/"index.html")
    if x.quality=="delivery" and x.approved_revision_sha!=before:raise ValueError("Final exige hash da revisao explicitamente aprovada por usuario")
    out.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run(c+["lint",str(d)],check=True)
    args=c+["render",str(d),"--output",str(out),"--quality",x.quality,"--fps","24","--workers","1"]
    if x.start is not None:args+=["--start",str(x.start)]
    if x.end is not None:args+=["--end",str(x.end)]
    subprocess.run(args,check=True)
    if sha(d/"index.html")!=before:raise ValueError("Composição alterada durante render; revise novamente.")
    report={"project":str(d.relative_to(ROOT)),"output":str(out.relative_to(ROOT)),"composition_sha256":before,"output_sha256":sha(out),"start":x.start,"end":x.end,"quality":x.quality,"media_signature":media_signature(d)}
    out.with_suffix(".studio.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":main()
