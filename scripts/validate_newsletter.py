from pathlib import Path
import re
from bs4 import BeautifulSoup
import json
issues=lambda base:{p.parent.name for p in Path(base).glob('vol-*/index.html')}
assert issues('newsletter')==issues('ko/newsletter')=={p.stem for p in Path('newsletter-media').glob('vol-*.json')},'Incomplete bilingual release'
for p in Path('newsletter').glob('vol-*/index.html'):
    q=Path('ko')/p
    assert q.exists(), f'Missing Korean edition: {p}'
    texts=[x.read_text() for x in (p,q)]
    soups=[BeautifulSoup(x.split('---',2)[-1],'html.parser') for x in texts]
    for tag in ('article','section'):
        ids=[[x.get('id') for x in s.select(tag+'[id]')] for s in soups]
        assert ids[0]==ids[1], (p,tag,ids)
    for s in soups:
        assert not s.select('#editorial-statistics-notes')
        for img in s.select('img[src]'):
            src=img['src']
            if src.startswith('/assets/'): assert Path(src[1:]).is_file(),src
    assert f'alternate_url: "/ko/{p.parent.as_posix()}/"' in texts[0]
    assert f'alternate_url: "/{p.parent.as_posix()}/"' in texts[1]
    m=json.loads(Path('newsletter-media',p.parent.name+'.json').read_text())
    ids=[a['id'] for a in m['articles']]
    assert len(ids)==len(set(ids)) and set(ids)=={a['id'] for a in soups[0].select('article[id]')}
    print('PASS',p)
