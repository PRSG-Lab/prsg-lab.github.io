"""Discovery only: search results never constitute media permission."""
import json, sys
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
    for name,url,params,key in providers:
        if name=='figshare' and not article.get('doi'): continue
        try:
            d=query(url,params)
            rows=d.get(key,[]) if key else d.get('message',{}).get('items',[]) if name=='crossref' else d.get('hits',{}).get('hits',[]) if name=='zenodo' else d
            for row in rows[:3]:
                results.append({'provider':name,'candidate':row,'status':'unreviewed','warning':'Verify identity and individual asset rights'})
        except Exception as e: results.append({'provider':name,'error':str(e)})
    return results
if __name__=='__main__':
    m=json.loads(Path(sys.argv[1]).read_text())
    out={a['id']:search(a) for a in m['articles']}
    Path(sys.argv[2]).write_text(json.dumps(out,ensure_ascii=False,indent=2))
