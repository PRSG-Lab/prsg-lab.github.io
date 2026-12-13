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

def place(content,aid,items,figures,inline=None):
    """Promote one reviewed item without copying it into the article twice."""
    if sum(bool(x.get('lead')) for x in items)+bool(inline)>1:
        raise ValueError('Multiple leads '+aid)
    def insert(match):
        body=match[1]
        body=re.sub(r'<!-- slot-media:[^>]*-->.*?<!-- /slot-media -->','',body,flags=re.S)
        lead=None
        if inline:
            matches=[m for m in re.finditer(r'<figure\b[^>]*>.*?</figure>',body,re.S)
                     if 'src="'+inline+'"' in m[0]]
            if len(matches)!=1: raise ValueError('Invalid inline lead '+aid)
            m=matches[0]
            lead=m[0]
            body=body[:m.start()]+body[m.end():]
        ends=[m.end() for m in re.finditer(r'</p>',body)]
        groups={}
        for item,fig in zip(items,figures,strict=True):
            if item.get('lead'):
                if 'after_p' in item: raise ValueError('Lead cannot specify after_p')
                lead=fig
                continue
            n=item.get('after_p')
            if n is None: continue
            if type(n)!=int or not 1<=n<=len(ends): raise ValueError('Invalid paragraph '+aid)
            groups.setdefault(n,[]).append(fig)
        for n in sorted(groups,reverse=True):
            at=ends[n-1]
            body=body[:at]+f'<!-- slot-media:{n} -->'+''.join(groups[n])+'<!-- /slot-media -->'+body[at:]
        if lead:
            h=re.search(r'</h3>',body)
            if not h: raise ValueError('Missing article heading '+aid)
            if not inline: lead='<!-- slot-media:lead -->'+lead+'<!-- /slot-media -->'
            body=body[:h.end()]+lead+body[h.end():]
        rest=''.join(fig for item,fig in zip(items,figures) if 'after_p' not in item and not item.get('lead'))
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

def external_visual(item,lang):
    """Render only source-hosted resources, without copying them into Pages."""
    kind=item['kind']
    if kind not in ('external_video','external_image') or item['rights']!='source-hosted' or 'file' in item:
        raise ValueError('Invalid remote media declaration')
    source=urlsplit(item['source'])
    if source.scheme!='https' or not source.hostname or source.username or source.password or source.port not in (None,443):
        raise ValueError('Expected a secure project page')
    def attr(key,extensions):
        val=item[key]
        p=urlsplit(val)
        if (p.scheme!='https' or p.netloc!=source.netloc or not p.path.lower().endswith(extensions)
                or '\\' in val or any(ord(c)<32 for c in val)):
            raise ValueError('Invalid project asset '+key)
        return html.escape(val,quote=True)
    title=html.escape(item['caption_'+lang],quote=True)
    img=('.jpg','.jpeg','.png','.webp','.gif','.avif')
    if kind=='external_image':
        return f'<img loading="lazy" decoding="async" src="{attr("url",img)}" alt="{title}">'
    track=''
    if item.get('subtitles'):
        track=f'<track kind="subtitles" src="{attr("subtitles",(".vtt",))}" srclang="en" label="English">'
    cors=' crossorigin="anonymous"' if track else ''
    return (f'<video class="nl-video" controls controlslist="nodownload" playsinline preload="none"{cors} '
            f'aria-label="{title}" poster="{attr("poster",img)}" src="{attr("url",(".mp4",".webm"))}">{track}</video>')
