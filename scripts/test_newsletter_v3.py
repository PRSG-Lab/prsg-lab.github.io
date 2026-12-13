import unittest,tempfile
from pathlib import Path
from newsletter_v3 import cached,digest,place,embed
from newsletter_discovery import candidates
from newsletter_open_data import render

class Tests(unittest.TestCase):
    def test_position(self):
        s='<article id="a"><p>Intro</p><p>Result</p></article>'
        f=lambda x: place(x,'a',[{'after_p':1}],['FIG'])
        self.assertEqual(f(f(s)),f(s))
        self.assertLess(f(s).index('FIG'),f(s).index('Result'))
        with self.assertRaises(ValueError):place(s,'a',[{'after_p':4}],['FIG'])
    def test_cache(self):
        with tempfile.TemporaryDirectory() as d:
            item=dict(url='x',sha256=digest(b'data'))
            self.assertRaises(ValueError,cached,Path(d),'001',item,lambda *_:(b'bad',None),20)
            cached(Path(d),'001',item,lambda *_:(b'data',None),20)
            self.assertEqual(cached(Path(d),'001',item,None,20),b'data')
    def test_candidate(self):
        a=candidates('https://example.org','<figure><img srcset="a.jpg 1x, b.jpg 2x"><figcaption>Results</figcaption></figure>')
        self.assertEqual(len(a),2)
        self.assertEqual(a[0]['status'],'review_required')
    def test_embed(self):
        x=dict(kind='vimeo',rights='official-embed',url='123456')
        self.assertIn('player.vimeo.com',embed(x))
        x['url']='//example.com'
        self.assertRaises(ValueError,embed,x)
    def test_geo(self):
        self.assertRaises(ValueError,render,b'{"features":[{"geometry":{"type":"Point","coordinates":[1,91]}}]}',dict(kind='geojson'),None)
        self.assertRaises(ValueError,render,b'x,y\nnan,1',dict(kind='line',x='x',y='y'),None)
    def test_lead(self):
        src='<article id="a"><h3>Heading</h3><p>Body</p></article>'
        run=lambda s:place(s,'a',[{'lead':True},{'after_p':1}],['<figure>First</figure>','Second'])
        result=run(src)
        self.assertEqual(result,run(result))
        self.assertLess(result.index('First'),result.index('Body'))
        self.assertLess(result.index('Body'),result.index('Second'))
        self.assertRaises(ValueError,place,src,'a',[{'lead':True}]*2,['a','b'])
    def test_inline(self):
        src='<article id="a"><h3>Heading</h3><p>Body</p><figure><iframe src="clip"></iframe></figure></article>'
        result=place(src,'a',[],[],'clip')
        self.assertIn('</h3><figure>',result)
        self.assertEqual(result.count('clip'),1)
        self.assertEqual(result,place(result,'a',[],[],'clip'))
    def test_external(self):
        from newsletter_v3 import external_visual
        x=dict(source='https://example.org/p/',kind='external_video',rights='source-hosted',url='https://example.org/a.mp4',poster='https://example.org/a.jpg',caption_en='A & B')
        html=external_visual(x,'en')
        self.assertIn('playsinline',html)
        self.assertIn('A &amp; B',html)
        self.assertNotIn('autoplay',html)
        for bad in ('http://example.org/a.mp4','https://example.org.evil.test/a.mp4','https://example.org/file.html'):
            self.assertRaises(ValueError,external_visual,dict(x,url=bad),'en')
        self.assertIn('<img ',external_visual(dict(x,kind='external_image',url=x['poster']),'en'))
