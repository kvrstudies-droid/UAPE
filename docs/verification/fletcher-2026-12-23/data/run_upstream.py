import pathlib, typst, io, json, os
from PIL import Image, ImageChops
FL=pathlib.Path(os.environ.get('FL_ROOT', '/tmp/fl'))
root=FL/'src'; pk=str(FL/'pk/packages')
res=[]
for t in sorted(root.glob('tests/**/test.typ')):
    d=t.parent; name=str(d.relative_to(root/'tests'))
    refs=sorted((d/'ref').glob('*.png'), key=lambda p:int(p.stem))
    try:
        out=typst.compile(str(t), root=str(root), package_path=pk, package_cache_path=pk, format='png', ppi=144, ignore_system_fonts=True)
    except Exception as e:
        res.append(dict(test=name,status='COMPILE_ERROR',detail=str(e)[:300],pages=0,refs=len(refs))); continue
    pages=out if isinstance(out,list) else [out]
    if not refs: res.append(dict(test=name,status='COMPILES_NO_REF',pages=len(pages),refs=0)); continue
    bad=[]
    if len(pages)!=len(refs): bad.append(f'page count {len(pages)} vs {len(refs)}')
    for i,(a,r) in enumerate(zip(pages,refs),1):
        A=Image.open(io.BytesIO(a)).convert('RGB'); R=Image.open(r).convert('RGB')
        if A.size!=R.size: bad.append(f'p{i} size {A.size} vs {R.size}'); continue
        m=ImageChops.difference(A,R).convert('L').point(lambda v:255 if v>1 else 0)
        n=sum(1 for v in m.getdata() if v)
        if n: 
            bad.append(f'p{i} {n} px differ ({100*n/(A.width*A.height):.3f}%)'); A.save(str(FL/f'diff_{name.replace("/","_")}_{i}.png'))
    res.append(dict(test=name,status='PASS' if not bad else 'DIFF',detail='; '.join(bad),pages=len(pages),refs=len(refs)))
json.dump(res,open(FL/'upstream.json','w'),indent=1)
import collections
print(collections.Counter(r['status'] for r in res), sum(r['pages'] for r in res),'pages')
for r in res:
    if r['status']!='PASS': print(r['test'],r['status'],r.get('detail','')[:250])
