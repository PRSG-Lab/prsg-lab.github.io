import tempfile, unittest
from pathlib import Path
from newsletter_open_data import render
class OpenDataTests(unittest.TestCase):
    def test_csv(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.png'
            render(b'x,y\n1,2\n2,3\n',dict(kind='line',x='x',y='y',xlabel='x',ylabel='y',title='Test fixture'),p)
            self.assertGreater(p.stat().st_size,100)
    def test_geojson(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.png'
            render(b'{"features":[{"geometry":{"type":"Point","coordinates":[127,35]}}]}',dict(kind='geojson',title='Test fixture'),p)
            self.assertGreater(p.stat().st_size,100)
