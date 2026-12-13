import unittest, tempfile, json, io, sys
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import newsletter_media as m
class MediaTests(unittest.TestCase):
    def test_discovery(self):
        page=b'<img src="logo.png"><img src="result.png"><img src="result.png"><iframe src="https://www.googletagmanager.com/x"></iframe><video src="demo.mp4"></video>'
        with patch.object(m,'fetch',return_value=(page,'https://example.org/')):
            self.assertEqual([x['url'] for x in m.discover('https://example.org/')],['https://example.org/result.png','https://example.org/demo.mp4'])
    def test_bilingual_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for prefix in ('','ko/'):
                p=root/f'{prefix}newsletter/vol-001/index.html';p.parent.mkdir(parents=True);p.write_text('<article id="test">Body</article>')
            buf=io.BytesIO();Image.new('RGB',(400,300),'blue').save(buf,'PNG')
            item=dict(kind='image',url='https://example.org/test.png',source='https://example.org/',credit='Synthetic test fixture',rights='CC0-1.0',evidence='https://example.org/license',caption_en='Test image',caption_ko='Test Korean caption')
            manifest=root/'manifest.json';manifest.write_text(json.dumps(dict(volume='001',articles=[dict(id='test',approved_media=[item])])))
            with patch.object(m,'ROOT',root),patch.object(m,'fetch',return_value=(buf.getvalue(),item['url'])),patch.object(m,'safe_url',side_effect=lambda x:x),patch.object(sys,'argv',['test',str(manifest),'--apply']):
                m.main();m.main()
            for prefix in ('','ko/'):
                s=(root/f'{prefix}newsletter/vol-001/index.html').read_text()
                self.assertEqual(s.count('<!-- original-media:test -->'),1)
                self.assertIn('Test image' if not prefix else 'Test Korean caption',s)
            self.assertEqual(len(list(root.glob('assets/**/*.webp'))),1)
if __name__=='__main__': unittest.main()
