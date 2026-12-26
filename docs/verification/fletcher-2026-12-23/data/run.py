import json, typst, pathlib, io, os, sys
from PIL import Image, ImageChops
ROOT=pathlib.Path(os.environ.get('FL_ROOT', '/tmp/fl'))
exec(open(ROOT/'probes.py').read())
pk=str(ROOT/'pk/packages'); d=ROOT/'probes'; d.mkdir(exist_ok=True)
PRE='''#set page(width:auto,height:auto,margin:5pt,fill:white)
#set text(10pt)
#import "@preview/fletcher:0.6.0" as fletcher: diagram, node, edge, cetz
'''
def comp(body, name, ppi=110):
    f=d/f'{name}.typ'; f.write_text(PRE+body)
    png,warn=typst.compile_with_warnings(str(f), package_path=pk, package_cache_path=pk, format='png', ppi=ppi, ignore_system_fonts=False)
    return png, warn
names=typst.query
(d/'m.typ').write_text(PRE+'#metadata(fletcher.marks.DEFAULT_MARKS.keys()) <m>')
marks=json.loads(typst.query(str(d/'m.typ'),'<m>',field='value',one=True,package_path=pk,package_cache_path=pk))
for m in marks:
    e=m.replace('\\','\\\\').replace('"','\\"')
    add("Mark (by name)", f'mark "{m}"', E(f'marks:(none,"{e}")'), E(''))
res=[]
for p in P:
    r=dict(p); r['status']='WORKS'; r['note']=''
    pre=f"#set page(margin:{p['margin']})\n" if p.get('margin') else ''
    if p.get('expect_error'):
        try: comp('#'+p['a'], p['id']+'a'); r['status']='FAILS'; r['note']='accepted without an error'
        except Exception as e: r['note']='rejected with: '+str(e).split('\n')[0][:200]
        res.append(r); continue
    try:
        a,w=comp(pre+'#'+p['a'], p['id']+'a'); (d/f"{p['id']}a.png").write_bytes(a)
        if w: r['note']='compiler warning: '+'; '.join(x.message for x in w)[:200]
    except Exception as e:
        r['status']='FAILS'; r['note']='compile error: '+str(e).split('\n')[0][:300]; res.append(r); continue
    if p['b'] is not None:
        try:
            b,_=comp(pre+'#'+p['b'], p['id']+'b'); (d/f"{p['id']}b.png").write_bytes(b)
            A=Image.open(io.BytesIO(a)).convert('RGB'); B=Image.open(io.BytesIO(b)).convert('RGB')
            if A.size==B.size and ImageChops.difference(A,B).getbbox() is None:
                r['status']='NO_EFFECT'; r['note']='output identical to the control'
        except Exception as e:
            r['status']='PROBE_ERROR'; r['note']='control failed: '+str(e).split('\n')[0][:300]
    if p['check'] and r['status']=='WORKS':
        try: comp(f"#context {{ assert({p['check']}) }}", p['id']+'c'); r['note']=(r['note']+' measured assertion passed').strip()
        except Exception as e: r['status']='FAILS'; r['note']='assertion: '+str(e).split('\n')[0][:300]
    res.append(r)
json.dump(res, open(ROOT/'results.json','w'), indent=1)
import collections
print(len(marks),'marks;',len(res),'probes', collections.Counter(r['status'] for r in res))
for r in res:
    if r['status']!='WORKS' or 'warning' in r['note']: print(r['id'],r['cat'],'|',r['name'],'|',r['status'],'|',r['note'][:220])
