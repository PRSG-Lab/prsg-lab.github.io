"""Discovery only: search results never constitute media permission."""
import json, sys, re, os
from pathlib import Path
from urllib.parse import urlencode
from newsletter_media import fetch
def query(base, params):
    raw,_=fetch(base+'?'+urlencode(params), 5_000_000)
    return json.loads(raw)
def search(article):
    title=article.get('search_title') or article.get('title') or article['id']
    results=[]
    providers=[
      ('openalex','https://api.openalex.org/works',{'search':title,'per-page':3},'results'),
      ('crossref','https://api.crossref.org/works',{'query.bibliographic':title,'rows':3},None),
      ('zenodo','https://zenodo.org/api/records',{'q':title,'size':3},None),
      ('figshare','https://api.figshare.com/v2/articles',{'resource_doi':article.get('doi',''),'page_size':3},None)]
    doi=(article.get('doi') or '').lower()
    if doi and os.getenv('UNPAYWALL_EMAIL'):
        try:
            from urllib.parse import quote
            oa=query('https://api.unpaywall.org/v2/'+quote(doi,safe='/'),{'email':os.environ['UNPAYWALL_EMAIL']})
            results.append({'provider':'unpaywall','same_doi':oa.get('doi','').lower()==doi,'location':oa.get('best_oa_location'),'status':'unreviewed'})
        except Exception: results.append({'provider':'unpaywall','error':'lookup failed'})
    for name,url,params,key in providers:
        if name=='figshare' and not article.get('doi'): continue
        try:
            d=query(url,params)
            rows=d.get(key,[]) if key else d.get('message',{}).get('items',[]) if name=='crossref' else d.get('hits',{}).get('hits',[]) if name=='zenodo' else d
            for row in rows[:3]:
                meta=row.get('metadata',row)
                key_title=meta.get('title') or ''
                if isinstance(key_title,list): key_title=key_title[0] if key_title else ''
                normalize=lambda x:re.sub(r'[^a-z0-9]','',x.lower())
                same_title=bool(key_title) and normalize(key_title)==normalize(title)
                found=str(meta.get('DOI') or meta.get('doi') or '').lower().removeprefix('https://doi.org/')
                arxiv=re.sub('v[0-9]+$','',article.get('arxiv') or '')
                same_id=bool(doi and doi==found or arxiv and re.search(r'(?<![0-9])'+re.escape(arxiv)+r'(?![0-9])',json.dumps([found,meta.get('url'),meta.get('ids')])))
                results.append({'provider':name,'candidate':row,'same_title':same_title,'identifier_match':same_id,'status':'unreviewed','warning':'Verify version, identity and individual asset rights'})
        except Exception as e: results.append({'provider':name,'error':str(e)})
    return results
if __name__=='__main__':
    m=json.loads(Path(sys.argv[1]).read_text())
    out={a['id']:search(a) for a in m['articles']}
    Path(sys.argv[2]).write_text(json.dumps(out,ensure_ascii=False,indent=2))
