import newsletter_v3 as v3
import argparse, json, re, hashlib, io, ipaddress, socket, html
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = 40_000_000
ROOT = Path(__file__).resolve().parents[1]
def safe_url(url):
    p=urlsplit(url)
    if p.scheme != 'https' or not p.hostname or p.username or p.password or p.port not in (None,443):
        raise ValueError('HTTPS public URL required')
    for item in socket.getaddrinfo(p.hostname,443):
        if not ipaddress.ip_address(item[4][0]).is_global:
            raise ValueError('Non-public address')
    return url
def fetch(url, limit):
    for _ in range(5):
        safe_url(url)
        with requests.get(url, timeout=(10,30), stream=True, allow_redirects=False, headers={'User-Agent':'PRSG-Newsletter/1.0'}) as r:
            if r.is_redirect:
                url=urljoin(url,r.headers['Location']); continue
            r.raise_for_status()
            chunks=[]; n=0
            for chunk in r.iter_content(65536):
                n+=len(chunk)
                if n>limit: raise ValueError('Size limit')
                chunks.append(chunk)
            return b''.join(chunks),url
    raise ValueError('Too many redirects')
def discover(source):
    data,url=fetch(source,4_000_000)
    soup=BeautifulSoup(data,'html.parser')
    out=[]; seen=set()
    for tag in list(soup.select('[srcset],[data-srcset]')):
        for part in (tag.get('srcset') or tag.get('data-srcset')).split(',')[:10]:
            if part.strip(): soup.append(soup.new_tag('img',src=part.split()[0]))
    for tag in soup.select('img,video,source,iframe,a[href]'):
        if tag.name=='a':
            if not re.search(r'\.(pdf|gif|mp4|webm)([?#]|$)|youtu\.be/|youtube\.com/watch|vimeo\.com/',tag['href'],re.I): continue
            tag['src']=tag['href']
        src=tag.get('data-src') or tag.get('data-original') or tag.get('src')
        if not src: continue
        candidate=urljoin(url,src)
        if urlsplit(candidate).scheme!='https': continue
        if candidate in seen: continue
        seen.add(candidate)
        if re.search(r'logo|favicon|sprite|tracking|googletagmanager|analytics|avatar|social-icon',candidate,re.I): continue
        if tag.name=='iframe' and urlsplit(candidate).hostname not in ('www.youtube.com','www.youtube-nocookie.com','player.vimeo.com'): continue
        out.append({'url':candidate,'kind':tag.name,'alt':tag.get('alt',''),'source':source,'status':'unreviewed'})
    # License signals are evidence candidates, not permission decisions.
    signals=[]
    for tag in soup.select('a[href], link[href]'):
        href=urljoin(url,tag.get('href',''))
        label=tag.get_text(' ',strip=True)
        if re.search(r'creativecommons.org/licenses/|creativecommons.org/publicdomain/|license|copyright|terms of use',href+' '+label,re.I):
            signals.append({'url':href,'label':label[:250]})
    for item in out:
        item['rights_signals']=signals[:15]
    return out[:80]
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('manifest'); ap.add_argument('--apply',action='store_true'); args=ap.parse_args()
    m=json.loads(Path(args.manifest).read_text()); v=m['volume']
    if not re.fullmatch(r'[0-9]{3,6}',v): raise ValueError('Invalid volume')
    report=[]; approved={}; seen=set(); failures=[]
    for article in m['articles']:
        aid=article['id']
        if not re.fullmatch(r'[a-z0-9-]+',aid): raise ValueError('Invalid article ID')
        if args.apply and v!='001' and ('inline' not in article or not m.get('revision')): raise ValueError('Declare inline assets and revision')
        if args.apply and not any(article.get(k) for k in ('approved_media', 'approved_data', 'inline')):
            raise ValueError(f'Vol.{v} {aid}: missing visual. Review a source or prepare a verified chart before publication.')
        for source in ([] if args.apply else article.get('sources',[])):
            try: report.extend(dict(x,article=aid) for x in discover(source))
            except Exception as e: report.append({'article':aid,'source':source,'error':str(e)})
        for item in article.get('approved_media',[]):
            try:
                if not all(item.get(k) for k in ('url','source','credit','rights','evidence','caption_en','caption_ko')): raise ValueError('Missing editorial approval metadata')
                if item['kind'] in ('external_video','external_image'):
                    safe_url(item['source'])
                    for language in ('en','ko'): v3.external_visual(item,language)
                    approved.setdefault(aid,[]).append(item)
                    continue
                if item['rights'] not in ('CC-BY-4.0','CC-BY-SA-4.0','CC-BY-NC-4.0','CC-BY-NC-SA-4.0','CC-BY-ND-4.0','CC-BY-NC-ND-4.0','CC0-1.0','CC-BY-SA-3.0-IGO','explicit-permission','official-embed','public-domain','PRSG-chart'): raise ValueError('Unsupported rights')
                safe_url(item['source']); safe_url(item['evidence'])
                if '-NC-' in item['rights'] and not item.get('noncommercial_confirmed'): raise ValueError('Noncommercial use must be confirmed')
                if item['rights']=='explicit-permission' and not item.get('permission_scope'): raise ValueError('Permission scope required')
                if item['rights']=='PRSG-chart' and (item['kind']!='chart' or not item.get('method')): raise ValueError('Chart provenance')
                if item['kind'] in ('youtube','vimeo'):
                    approved.setdefault(aid,[]).append(dict(item,embed=v3.embed(item)))
                elif 'file' in item:
                    approved.setdefault(aid,[]).append(dict(item,local=v3.approved_local(ROOT,v,item)))
                elif item['kind']=='mp4':
                    if item['rights']=='official-embed' or not item.get('sha256'):
                        raise ValueError('MP4 redistribution approval and checksum required')
                    raw=v3.cached(ROOT,v,item,fetch,40_000_000)
                    if raw[4:8]!=b'ftyp' or b'moov' not in raw: raise ValueError('Invalid MP4')
                    rel=f'assets/newsletter/vol-{v}/video-{item["sha256"][:16]}.mp4'
                    if args.apply:
                        target=ROOT/rel
                        target.parent.mkdir(parents=True,exist_ok=True)
                        target.write_bytes(raw)
                    approved.setdefault(aid,[]).append(dict(item,local='/'+rel))
                elif item['kind']=='image':
                    if item['rights']=='official-embed': raise ValueError('Image download not authorized')
                    raw=v3.cached(ROOT,v,item,fetch,20_000_000)
                    digest=hashlib.sha256(raw).hexdigest()
                    if digest in seen: raise ValueError('Duplicate approval')
                    with Image.open(io.BytesIO(raw)) as im:
                        if min(im.size)<200: raise ValueError('Image too small')
                        if getattr(im,'is_animated',False): raise ValueError('Animated media requires separate review')
                        preserve='-ND-' in item['rights'] or item.get('preserve_original',False)
                        if preserve:
                            ext={'PNG':'png','JPEG':'jpg','WEBP':'webp','GIF':'gif'}.get(im.format)
                            if not ext: raise ValueError('Unsupported original format')
                        else:
                            im=ImageOps.exif_transpose(im).convert('RGB'); im.thumbnail((1800,1800)); ext='webp'
                        rel=f'assets/newsletter/vol-{v}/original-{digest[:16]}.{ext}'
                        if args.apply:
                            target=ROOT/rel; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(raw) if preserve else im.save(target,'WEBP',quality=88)
                    seen.add(digest); approved.setdefault(aid,[]).append(dict(item,local='/'+rel))
                else: raise ValueError('Unsupported media kind')
            except Exception as e:
                failures.append({'article':aid,'url':item.get('url'),'error':str(e)})
    Path('media-discovery-report.json').write_text(json.dumps({'volume':v,'candidates':report,'approved':approved,'approval_failures':failures},ensure_ascii=False,indent=2))
    if failures: raise ValueError('Approved media validation failed; see report')
    if not args.apply: return
    outputs=[]
    for lang,prefix in [('en',''),('ko','ko/')]:
        path=ROOT/f'{prefix}newsletter/vol-{v}/index.html'
        content=path.read_text()
        if 'revision' in m:
            if not re.fullmatch('[a-zA-Z0-9-]+',m['revision']): raise ValueError('Invalid revision')
            content=re.sub(r'<span hidden data-media-revision="[^"]+"></span>','',content)
            content+=f'<span hidden data-media-revision="{m["revision"]}"></span>'
        for a in m['articles']:
            aid=a['id']; items=approved.get(aid,[])
            marker=f'<!-- original-media:{aid} -->'
            end=f'<!-- /original-media:{aid} -->'
            content=re.sub(re.escape(marker)+r'.*?'+re.escape(end),'',content,flags=re.S)
            figures=[]
            for item in items:
                e=html.escape
                caption=e(item['caption_'+lang]); source=e(item['source'],quote=True); credit=e(item['credit']); rights=e(item['rights']); evidence=e(item['evidence'],quote=True)
                if item['kind'] in ('external_video','external_image'):
                    visual=v3.external_visual(item,lang)
                    label='원본 프로젝트' if lang=='ko' else 'Project page'
                    figures.append(f'<figure class="nl-figure nl-stream" data-reviewed="{item["kind"]}">{visual}<figcaption>{caption} · {credit} · <a href="{source}">{label}</a></figcaption></figure>')
                    continue
                if item['kind']=='mp4': visual=f'<video class="nl-video" controls playsinline preload="metadata" src="{item["local"]}"></video>'
                elif 'local' in item: visual=f'<a href="{item["local"]}"><img loading="lazy" src="{item["local"]}" alt="{caption}"></a>'
                else: visual=f'<iframe class="nl-video" src="{item["embed"]}" title="{caption}" loading="lazy" allowfullscreen></iframe>'
                note=e(item.get('changes_'+lang,item.get('changes','Original file' if item.get('preserve_original') or '-ND-' in rights else 'Display copy')))
                figures.append(f'<figure class="nl-figure" data-reviewed="{e(item["kind"])}">{visual}<figcaption>{caption} · {credit} · {note} · <a href="{evidence}">{rights}</a> · <a href="{source}">Source</a></figcaption></figure>')
            inline=a.get('lead_inline')
            if inline and inline not in a.get('inline',[]): raise ValueError('Undeclared lead '+aid)
            if not inline and not any(i.get('lead') for i in items):
                if items and '<h3' in content:
                    items=[dict(i) for i in items]
                    items[0].pop('after_p',None)
                    items[0]['lead']=True
                elif a.get('inline'): inline=a['inline'][0]
            content=v3.place(content,aid,items,figures,inline)
        outputs.append((path,content))
    for path,content in outputs: path.write_text(content)
if __name__=='__main__': main()
