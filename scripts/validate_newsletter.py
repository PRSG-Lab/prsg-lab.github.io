from pathlib import Path
import re
from bs4 import BeautifulSoup
import json
titles = set()

def archive_fields(text, path):
    header = text.split('---', 2)[1]
    def field(name):
        match = re.search(r'^' + name + r':[ \t]*(.+)$', header, re.M)
        assert match, f'{path}: missing {name}'
        value = json.loads(match[1])
        assert isinstance(value, str) and value.strip(), f'{path}: empty {name}'
        return value.strip()
    title = field('archive_title').casefold()
    key = (field('lang'), title)
    assert title != field('title').casefold() and key not in titles, f'{path}: repeated archive title'
    titles.add(key)
    field('cover_alt')
    cover = field('cover')
    assert re.fullmatch(r'/assets/newsletter/' + re.escape(path.parent.name) + r'/[\w.-]+\.(?:svg|png|jpe?g|webp|avif)', cover), (path, cover)
    assert Path(cover[1:]).is_file(), (path, cover)
    return cover

issues=lambda base:{p.parent.name for p in Path(base).glob('vol-*/index.html')}
assert issues('newsletter')==issues('ko/newsletter')=={p.stem for p in Path('newsletter-media').glob('vol-*.json')},'Incomplete bilingual release'
for p in Path('newsletter').glob('vol-*/index.html'):
    q=Path('ko')/p
    assert q.exists(), f'Missing Korean edition: {p}'
    texts=[x.read_text() for x in (p,q)]
    covers = [archive_fields(t, path) for t, path in zip(texts, (p, q))]
    assert covers[0] == covers[1], (p, covers)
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
