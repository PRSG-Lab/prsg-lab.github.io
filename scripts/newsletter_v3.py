"""Reviewed, content-addressed assets. Discovery never grants publication rights."""
import hashlib, html, re
from pathlib import Path
from urllib.parse import urlsplit

def digest(data):
    return hashlib.sha256(data).hexdigest()

def cached(root,volume,entry,fetch,limit):
    key=entry.get('sha256','')
    if key and not re.fullmatch('[0-9a-f]{64}',key):
        raise ValueError('Invalid sha256')
    path=root/'newsletter-media'/'cache'/volume/key
    raw=path.read_bytes() if key and path.is_file() else fetch(entry['url'],limit)[0]
    if len(raw)>limit or key and digest(raw)!=key:
        raise ValueError('Source size or checksum mismatch')
    if key and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(raw)
    return raw

def embed(item):
    provider=item['kind']
    pattern,base={'youtube':(r'[a-zA-Z0-9_-]{11}','https://www.youtube-nocookie.com/embed/'),
                  'vimeo':(r'[0-9]{5,12}','https://player.vimeo.com/video/')}[provider]
    if item['rights']!='official-embed' or not re.fullmatch(pattern,item['url']):
        raise ValueError('Invalid player')
    return base+item['url']

def place(content,aid,items,figures):
    def insert(match):
        body=match[1]
        body=re.sub(r'<!-- slot-media:[^>]*-->.*?<!-- /slot-media -->','',body,flags=re.S)
        ends=[m.end() for m in re.finditer(r'</p>',body)]
        groups={}
        for item,fig in zip(items,figures,strict=True):
            n=item.get('after_p')
            if n is None: continue
            if type(n)!=int or not 1<=n<=len(ends): raise ValueError('Invalid paragraph '+aid)
            groups.setdefault(n,[]).append(fig)
        for n in sorted(groups,reverse=True):
            at=ends[n-1]
            body=body[:at]+f'<!-- slot-media:{n} -->'+''.join(groups[n])+'<!-- /slot-media -->'+body[at:]
        rest=''.join(fig for item,fig in zip(items,figures) if 'after_p' not in item)
        if rest: body+=f'<!-- original-media:{aid} -->'+rest+f'<!-- /original-media:{aid} -->'
        return body+'</article>'
    result,n=re.subn(r'(<article id="'+re.escape(aid)+r'">.*?)</article>',insert,content,flags=re.S)
    if n!=1: raise ValueError('Missing or duplicate article '+aid)
    return result

def approved_local(root,v,item):
    """A prepared figure, original chart or rights-cleared MP4 with a frozen hash."""
    filename=item['file']
    if not re.fullmatch(r'[a-z0-9-]+\.(webp|jpg|png|gif|mp4)',filename): raise ValueError(filename)
    rel=f'assets/newsletter/vol-{v}/'+filename
    raw=(root/rel).read_bytes()
    if len(raw)>40_000_000 or digest(raw)!=item['sha256']: raise ValueError('Local asset mismatch '+filename)
    if item['rights']=='official-embed': raise ValueError('Cannot download embed')
    if item['kind']=='figure':
        if '-ND-' in item['rights'] or not all(item.get(k) for k in ('page','figure','rect','pdf_sha256','changes')):
            raise ValueError('Figure provenance or adaptation rights missing')
    if item['kind']=='mp4':
        if not filename.endswith('.mp4') or raw[4:8]!=b'ftyp': raise ValueError('Invalid MP4')
    else:
        from PIL import Image
        import io
        with Image.open(io.BytesIO(raw)) as im: im.verify()
    return '/'+rel
