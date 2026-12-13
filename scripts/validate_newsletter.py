from pathlib import Path
import re
from bs4 import BeautifulSoup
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
    print('PASS',p)
