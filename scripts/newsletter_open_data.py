"""Render reviewed public CSV/GeoJSON data; never infer or fabricate values."""
import csv, io, json, re, hashlib, html, math, sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from newsletter_media import fetch, ROOT
def render(raw, spec, target):
    fig, ax=plt.subplots(figsize=(9,5),layout='constrained')
    try:
        kind=spec['kind']
        if kind in ('line','scatter','bar'):
            rows=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
            if not 1<=len(rows)<=100000: raise ValueError('CSV row limit')
            x=[r[spec['x']] for r in rows]; y=[float(r[spec['y']]) for r in rows]
            if not all(math.isfinite(v) for v in y): raise ValueError('Nonfinite values')
            if kind!='bar': x=[float(v) for v in x]
            if kind!='bar' and not all(map(math.isfinite,x)): raise ValueError('Invalid x')
            if kind=='bar' and len(x)>50: raise ValueError('Too many categories')
            getattr(ax,kind if kind!='line' else 'plot')(x,y)
            ax.set_xlabel(spec['xlabel']); ax.set_ylabel(spec['ylabel'])
        elif kind=='geojson':
            d=json.loads(raw)
            if 'crs' in d and 'CRS84' not in str(d['crs']): raise ValueError('Require CRS84')
            count=0
            def check(coords):
                nonlocal count
                if isinstance(coords[0],list):
                    for part in coords: check(part)
                else:
                    count+=1
                    if count>250000 or not (-180<=coords[0]<=180 and -90<=coords[1]<=90): raise ValueError('Invalid coordinates')
            features=d['features']
            if not 1<=len(features)<=10000: raise ValueError('Feature limit')
            def draw(g):
                t,c=g['type'],g['coordinates']
                if t=='Point': ax.scatter(c[0],c[1],s=5)
                elif t in ('LineString','MultiPoint'): ax.plot([p[0] for p in c],[p[1] for p in c],'.' if t=='MultiPoint' else '-')
                elif t=='Polygon':
                    for ring in c: ax.plot([p[0] for p in ring],[p[1] for p in ring])
                elif t in ('MultiPolygon','MultiLineString'):
                    for part in c: draw({'type':t[5:],'coordinates':part})
                else: raise ValueError('Unsupported geometry')
            for f in features: check(f['geometry']['coordinates']); draw(f['geometry'])
            ax.set_xlabel('Longitude (deg)'); ax.set_ylabel('Latitude (deg)')
            ax.set_aspect('equal',adjustable='datalim')
        else: raise ValueError('Unsupported visualization')
        ax.set_title(spec['title']); ax.grid(alpha=.2)
        fig.savefig(target,dpi=160)
    finally: plt.close(fig)
def main(path):
    m=json.loads(Path(path).read_text()); v=m['volume']
    if not re.fullmatch(r'[0-9]{3,6}',v): raise ValueError('Invalid volume')
    report=[]; blocks={}
    for a in m['articles']:
        aid=a['id']
        if not re.fullmatch(r'[a-z0-9-]+',aid): raise ValueError('Invalid article')
        for s in a.get('approved_data',[]):
            try:
                for k in ('url','source','evidence','rights','credit','title','caption_en','caption_ko','method'):
                    if not s.get(k): raise ValueError('Missing '+k)
                if s['rights'] not in ('CC0-1.0','CC-BY-4.0','CC-BY-SA-4.0','public-domain'): raise ValueError('Data adaptation rights not approved')
                from newsletter_media import safe_url
                safe_url(s['source']); safe_url(s['evidence'])
                from newsletter_v3 import cached
                raw=cached(ROOT,v,s,fetch,10_000_000)
                digest=hashlib.sha256(raw).hexdigest()
                if s.get('sha256') and s['sha256']!=digest: raise ValueError('Dataset checksum changed')
                key=hashlib.sha256((digest+json.dumps(s,sort_keys=True)).encode()).hexdigest()[:16]
                rel=f'assets/newsletter/vol-{v}/data-{key}.png'
                target=ROOT/rel; target.parent.mkdir(parents=True,exist_ok=True)
                render(raw,s,target)
                blocks.setdefault(aid,[]).append((s,rel,digest))
                report.append({'article':aid,'asset':rel,'sha256':digest,'status':'rendered'})
            except Exception as e: report.append({'article':aid,'status':'skipped','error':str(e)})
    for lang,prefix in [('en',''),('ko','ko/')]:
        p=ROOT/f'{prefix}newsletter/vol-{v}/index.html'; content=p.read_text()
        for a in m['articles']:
            aid=a['id']; start=f'<!-- open-data:{aid} -->'; end=f'<!-- /open-data:{aid} -->'
            content=re.sub(re.escape(start)+r'.*?'+re.escape(end),'',content,flags=re.S)
            figures=[]
            for s,rel,digest in blocks.get(aid,[]):
                e=html.escape; label='PRSG visualization of public data; not original paper figure' if lang=='en' else 'PRSG 공개 데이터 시각화; 원 논문 Figure 아님'
                figures.append(f'<figure class="nl-figure" data-reviewed="data"><img loading="lazy" src="/{rel}" alt="{e(s["caption_"+lang])}"><figcaption>{label}. {e(s["caption_"+lang])} · {e(s["method"])} · {e(s["credit"])} · <a href="{e(s["evidence"])}">{e(s["rights"])}</a> · <a href="{e(s["source"])}">Data source</a> · SHA256: {digest}</figcaption></figure>')
            if figures:
                if not a.get('inline') and not a.get('approved_media'):
                    header=r'(<article id="'+re.escape(aid)+r'">(?:(?!</article>).)*?</h3>)'
                    first=figures.pop(0)
                    content,n=re.subn(header,lambda x:x[1]+start+first+end,content,count=1,flags=re.S)
                    if not n: raise ValueError('Missing title '+aid)
                    if not figures: continue
                pattern=r'(<article id="'+re.escape(aid)+r'">.*?)(</article>)'
                content,n=re.subn(pattern,lambda m:m[1]+start+'\n'+'\n'.join(figures)+'\n'+end+m[2],content,count=1,flags=re.S)
                if n!=1: raise ValueError('Missing article '+aid)
        p.write_text(content)
    print(json.dumps(report,ensure_ascii=False))
    if any(r['status']=='skipped' for r in report): raise ValueError('Missing approved data')
if __name__=='__main__': main(sys.argv[1])
