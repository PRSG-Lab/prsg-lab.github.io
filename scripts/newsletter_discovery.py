"""Optional private discovery, isolated from publication. Never execute a page with editor credentials."""
import argparse, io, json, re
from urllib.parse import urljoin,urlsplit,quote
from bs4 import BeautifulSoup
from newsletter_media import fetch,safe_url
from PIL import Image

def dhash(raw):
    with Image.open(io.BytesIO(raw)) as im:
        small=im.convert('L').resize((9,8))
        return sum(int(small.getpixel((x,y))>small.getpixel((x+1,y)))<<(9*y+x) for x in range(8) for y in range(8))

def candidates(url,markup):
    soup=BeautifulSoup(markup,'html.parser')
    signals=[urljoin(url,t['href']) for t in soup.select('a[href]') if re.search(r'license|creativecommons|copyright|terms',t['href']+t.get_text(),re.I)]
    out={}
    for el in soup.select('picture source, img, video, video source, iframe, a[href]'):
        parent=el.find_parent('figure')
        cap=parent.select_one('figcaption') if parent else None
        caption=(cap.get_text(' ',strip=True) if cap else el.get('alt') or el.get('title') or el.get_text(' ',strip=True))[:600]
        urls=[el.get(k,'') for k in ('src','data-src','poster','href','data-original')]
        for k in ('srcset','data-srcset'):
            urls.extend(v.split()[0] for v in el.get(k,'').split(',') if v.strip())
        for u in filter(None,urls):
            full=urljoin(url,u)
            if not full.startswith('https://') or re.search('logo|avatar|favicon|sprite|tracking',full,re.I): continue
            if el.name=='a' and not re.search(r'youtu|vimeo|\.pdf|\.mp4|\.gif|supplement|figshare|zenodo',full,re.I): continue
            rank=3*bool(cap)+2*bool(re.search('compar|result|error|fail|demo|ablation',caption,re.I))+int(bool(caption))
            out[full]=dict(url=full,source=url,caption=caption,rights_signals=signals[:12],rank=rank,status='review_required')
    return sorted(out.values(),key=lambda r:-r['rank'])[:80]

def dynamic(url):
    from playwright.sync_api import sync_playwright
    safe_url(url)
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        try:
            page=browser.new_page(service_workers='block',accept_downloads=False)
            def route(r):
                try:
                    safe_url(r.request.url)
                    if r.request.method!='GET' or r.request.resource_type not in ('document','script','stylesheet','xhr','fetch'): return r.abort()
                    if urlsplit(r.request.url).hostname!=urlsplit(url).hostname:return r.abort()
                except Exception:return r.abort()
                r.continue_()
            page.route('**/*',route)
            page.goto(url,wait_until='domcontentloaded',timeout=20000)
            for _ in range(6):
                page.mouse.wheel(0,900);page.wait_for_timeout(350)
            return candidates(page.url,page.content())
        finally: browser.close()

def inspect(url,js=False,images=False):
    rows=dynamic(url) if js else candidates(url,fetch(url,5000000)[0])
    if images:
        hashes={}
        for r in rows[:24]:
            if not re.search(r'\.(jpg|jpeg|png|webp)(\?|$)',r['url'],re.I):continue
            try:
                h=dhash(fetch(r['url'],8000000)[0])
                r['similar_to']=[k for k,v in hashes.items() if (h^v).bit_count()<=5]
                hashes[r['url']]=h
            except Exception as e:r['error']=str(e)
    return rows

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('url');ap.add_argument('--dynamic',action='store_true');ap.add_argument('--images',action='store_true')
    args=ap.parse_args()
    print(json.dumps(inspect(args.url,args.dynamic,args.images),indent=2,ensure_ascii=False))
