"""Offline preparation. Use on reviewed inputs in a private staging directory."""
import argparse, json, re, sys
from pathlib import Path
from newsletter_v3 import digest

def extract(pdf, spec, target):
    import pymupdf as pdfkit
    if pdf.stat().st_size>100_000_000: raise ValueError('PDF size limit')
    with pdfkit.open(pdf) as doc:
        if not doc.is_pdf or doc.is_encrypted or len(doc)>500: raise ValueError('Unsupported document')
        if not spec:
            return [dict(page=p.number+1,caption=b[4].strip(),caption_box=b[:4]) for p in doc for b in p.get_text('blocks') if re.match(r'^(Figure|Fig\.)\s+\w+',b[4],re.I)]
        if spec['rights'] not in ('CC-BY-4.0','CC-BY-SA-4.0','CC0-1.0','public-domain','explicit-permission') or not spec.get('evidence'): raise ValueError('Review required')
        page=doc[spec['page']-1]; box=pdfkit.Rect(spec['rect'])
        if box.is_empty or not page.rect.contains(box) or box.height*box.width>2000000: raise ValueError('Crop')
        label='Figure '+spec['figure']+'.'
        caption=next(b[4] for b in page.get_text('blocks') if b[4].startswith(label))
        pix=page.get_pixmap(matrix=pdfkit.Matrix(3,3),clip=box,alpha=False)
        from PIL import Image
        Image.frombytes('RGB',(pix.width,pix.height),pix.samples).save(target,quality=92)
        return dict(pdf_sha256=digest(pdf.read_bytes()),sha256=digest(target.read_bytes()),original_caption=caption.strip())

def spatial(path,spec,target):
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    if path.stat().st_size>150_000_000 or not all(spec.get(k) for k in ('source','credit','rights','method','units','crs')): raise ValueError('Check size and metadata')
    kind=path.suffix.lower()
    fig,ax=plt.subplots(figsize=(10,6),layout='constrained')
    if kind in ('.tif','.tiff'):
        import rasterio
        with rasterio.open(path,driver='GTiff') as ds:
            if not ds.crs or str(ds.crs)!=spec['crs'] or ds.width*ds.height>60000000 or ds.transform.b or ds.transform.d or ds.transform.e>=0 or ds.transform.a<=0: raise ValueError('Check CRS, dimensions and orientation')
            def band(i):
                return ds.read(i,masked=True).astype(float)*ds.scales[i-1]+ds.offsets[i-1]
            bands=spec['bands']; z=band(bands[0])
            mode=spec.get('mode','height')
            if mode=='ndvi':
                red=band(bands[1]); z=np.ma.divide(z-red,z+red)
            if mode=='rgb':
                z=np.ma.dstack([band(i) for i in bands]); z=np.clip((z-spec['min'])/(spec['max']-spec['min']),0,1)
            if mode=='hillshade':
                from matplotlib.colors import LightSource
                if not ds.crs.is_projected or ds.crs.linear_units!='metre' or spec['units']!='m': raise ValueError('Metric grid required')
                z=LightSource(azdeg=315,altdeg=45).hillshade(z,dx=ds.res[0],dy=ds.res[1])
            a,b,c,d=ds.bounds
            im=ax.imshow(z,extent=(a,c,b,d),cmap='gray' if mode=='hillshade' else 'terrain')
            if mode!='rgb': fig.colorbar(im,label=mode if mode in ('ndvi','hillshade') else spec['units'])
    elif kind in ('.las','.laz','.ply'):
        if kind=='.ply':
            from plyfile import PlyData
            points=PlyData.read(path)['vertex']
            xyz=np.column_stack([points[k] for k in 'xyz'])
        else:
            import laspy
            with laspy.open(path) as reader:
                if reader.header.point_count>5000000: raise ValueError('Subset first')
                points=reader.read(); xyz=points.xyz
        ids=np.random.default_rng(0).choice(len(xyz),min(len(xyz),120000),replace=False)
        x,y,z=xyz[ids].T
        if not np.isfinite([x,y,z]).all(): raise ValueError('Invalid coordinates')
        mode=spec.get('mode','height')
        if mode=='rgb': colors=np.column_stack([points[k][ids] for k in ('red','green','blue')])/spec['max']
        elif mode=='intensity': colors=points['intensity'][ids]
        else: colors=z
        im=ax.scatter(x,y,c=colors,s=.45)
        if mode!='rgb': fig.colorbar(im,label='Intensity' if mode=='intensity' else spec['units'])
    elif kind in ('.obj','.glb'):
        import trimesh
        import io
        mesh=trimesh.load(io.BytesIO(path.read_bytes()),file_type=kind[1:],force='mesh',allow_remote=False,skip_materials=True)
        if not 1<=len(mesh.faces)<=150000: raise ValueError('Subset mesh')
        ax.remove(); ax=fig.add_subplot(projection='3d')
        ax.plot_trisurf(*mesh.vertices.T,triangles=mesh.faces,cmap='terrain')
        ax.set_box_aspect(np.array(mesh.extents, dtype=float, copy=True))
    else: raise ValueError('Unsupported format')
    if kind not in ('.obj','.glb'): ax.set_aspect('equal')
    ax.set_title(spec['title']); ax.set_xlabel(spec['crs']); fig.savefig(target,dpi=165); plt.close(fig)
    return dict(source_sha256=digest(path.read_bytes()),sha256=digest(target.read_bytes()))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('input',type=Path); p.add_argument('--spec',type=Path); p.add_argument('--output',type=Path)
    a=p.parse_args(); spec=json.loads(a.spec.read_text()) if a.spec else {}
    result=(extract if a.input.suffix.lower()=='.pdf' else spatial)(a.input,spec,a.output)
    print(json.dumps(result,ensure_ascii=False,indent=2))
