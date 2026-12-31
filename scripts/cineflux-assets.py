"""Search metadata for open licensed images and non-musical sound effects.
Nothing is downloaded; verify rights at the originating page before import."""
import argparse, datetime as dt, hashlib, html, json, re
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode,urlparse
from urllib.error import HTTPError,URLError
UA="CineFlux/0.1 (individual local stock media discovery)"
LICENSES={"cc0","pdm","by","by-sa"}
def fetch(base,params):
    req=Request(base+"?"+urlencode(params),headers={"User-Agent":UA,"Accept":"application/json"})
    with urlopen(req,timeout=25) as r: data=json.load(r)
    if data.get("error"): raise ValueError("API error: "+str(data["error"].get("code","unknown")))
    return data
def plain(x):
    return html.unescape(re.sub(r"<[^>]*>","",str(x or ""))).strip()
def openverse(kind,q,n):
    endpoint="audio" if kind=="sfx" else "images"
    params={"q":q,"license":"cc0,pdm,by,by-sa","page_size":n,"mature":"false"}
    if kind=="sfx":params["category"]="sound_effect"
    data=fetch("https://api.openverse.org/v1/"+endpoint+"/",params)
    out=[]
    for x in data.get("results",[]):
        if x.get("license") not in LICENSES: continue
        if kind=="sfx" and x.get("category")!="sound_effect":continue
        out.append({"status":"SOURCE_REVIEW_REQUIRED","provider":"Openverse","kind":kind,"title":x.get("title"),"creator":x.get("creator"),"source_page":x.get("foreign_landing_url"),"license":x.get("license"),"license_url":x.get("license_url"),"attribution_suggested":x.get("attribution"),"provider_id":x.get("id"),"category":x.get("category")})
    return out
def commons(kind,q,n):
    if kind=="sfx":q=q+" filetype:audio"
    else:q=q+" filetype:bitmap"
    data=fetch("https://commons.wikimedia.org/w/api.php",{"action":"query","generator":"search","gsrsearch":q,"gsrnamespace":6,"gsrlimit":n,"prop":"imageinfo","iiprop":"mime|url|extmetadata","format":"json","formatversion":2})
    out=[]
    for page in data.get("query",{}).get("pages",[]):
        i=next(iter(page.get("imageinfo",[])),{})
        mime=i.get("mime","")
        if not mime.startswith("audio/" if kind=="sfx" else "image/"):continue
        meta=i.get("extmetadata",{})
        val=lambda key:plain(meta.get(key,{}).get("value",""))
        lic=val("LicenseShortName")
        if val("NonFree").lower()=="true" or not lic:continue
        out.append({"status":"SOURCE_REVIEW_REQUIRED","provider":"Wikimedia Commons","kind":kind,"title":page.get("title"),"creator":val("Artist"),"source_page":i.get("descriptionurl"),"license":lic,"license_url":val("LicenseUrl"),"attribution_suggested":val("Attribution") or val("Artist"),"restrictions":val("Restrictions"),"description":val("ImageDescription"),"provider_id":page.get("pageid"),"warning":"Confirm by source-page inspection. For audio: verify it is a sound effect, NOT music."})
    return out
def digest(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def https(url):
    return isinstance(url,str) and urlparse(url).scheme=="https" and bool(urlparse(url).hostname)
def register(local,meta,manifest):
    """Register already-present authorized local asset with verified metadata."""
    data=json.loads(meta.read_text(encoding="utf-8-sig"))
    for field in ("kind","title","creator","source_page","license","license_url","attribution","source_review","reviewed_at","rights_review"):
        if not data.get(field):raise ValueError("Metadado obrigatorio ausente: "+field)
    if data["kind"] not in ("image","sfx"): raise ValueError("Apenas imagem e efeito sonoro; musica nao e aceita por este registro")
    if data["source_review"]!="verified" or data["rights_review"]!="cleared":raise ValueError("Fonte/licenca/restricoes nao confirmadas")
    if not https(data["source_page"]) or not https(data["license_url"]): raise ValueError("Use URLs HTTPS da fonte e da licenca")
    license_url=urlparse(data["license_url"])
    if license_url.hostname not in ("creativecommons.org","www.creativecommons.org"):raise ValueError("Licenca fora da allowlist; revise separadamente")
    if not re.match(r"^/(licenses/(by|by-sa)/[1-4]\.0/?|publicdomain/(zero|mark)/1\.0/?)$",license_url.path):raise ValueError("Licenca nao aceita pela allowlist basica. Nao usar NC/ND ou licenca ambigua.")
    if data["kind"]=="sfx" and data.get("non_musical_confirmed") is not True:raise ValueError("Audio sem confirmacao de efeito sonoro nao musical")
    if not local.is_file():raise ValueError("Arquivo local ausente (obtenha da fonte com direitos confirmados; nao ha download automatico)")
    valid_ext={"image":{".jpg",".jpeg",".png",".webp",".gif",".svg"},"sfx":{".wav",".ogg",".mp3",".flac",".m4a"}}
    if local.suffix.lower() not in valid_ext[data["kind"]]:raise ValueError("Extensao nao corresponde ao tipo")
    record={**data,"sha256":digest(local),"bytes":local.stat().st_size,"local_filename":local.name}
    if manifest.exists():
        items=json.loads(manifest.read_text(encoding="utf-8-sig"))
    else:items=[]
    if any(x["sha256"]==record["sha256"] for x in items):raise ValueError("Arquivo ja registrado; evite duplicacao")
    items.append(record)
    manifest.parent.mkdir(parents=True,exist_ok=True)
    temp=manifest.with_suffix(".tmp")
    if temp.exists():raise ValueError("Manifesto temporario existente; verificar antes de substituir")
    with temp.open("x",encoding="utf-8") as f:json.dump(items,f,ensure_ascii=False,indent=2)
    temp.replace(manifest)
    return record
def main():
    p=argparse.ArgumentParser()
    s=p.add_subparsers(dest="mode",required=True)
    a=s.add_parser("search");a.add_argument("kind",choices=["image","sfx"]);a.add_argument("query");a.add_argument("--provider",choices=["openverse","commons","both"],default="both");a.add_argument("--limit",type=int,default=6);a.add_argument("--output",type=Path)
    a=s.add_parser("register");a.add_argument("--file",required=True,type=Path);a.add_argument("--metadata",required=True,type=Path);a.add_argument("--manifest",required=True,type=Path)
    x=p.parse_args()
    if x.mode=="register":
        print(json.dumps(register(x.file,x.metadata,x.manifest),ensure_ascii=False,indent=2));return
    if not 1<=x.limit<=10 or not x.query.strip():p.error("limite de 1 a 10 resultados por provedor e busca nao vazia")
    providers={"openverse":openverse,"commons":commons}
    result={"query":x.query,"kind":x.kind,"search_only":True,"searched_at":dt.datetime.now(dt.timezone.utc).isoformat(),"results":[],"errors":[]}
    for name,f in providers.items():
        if x.provider not in (name,"both"):continue
        try:result["results"].extend(f(x.kind,x.query,x.limit))
        except (HTTPError,URLError,TimeoutError,ValueError) as e:result["errors"].append({"provider":name,"error":str(e)})
    if x.output:
        x.output.parent.mkdir(parents=True,exist_ok=True)
        with x.output.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if result["errors"] and not result["results"]:raise SystemExit(1)
if __name__=="__main__":main()
