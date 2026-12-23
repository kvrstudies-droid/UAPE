import json, random, pathlib, re
from urllib.parse import unquote
from uape_layout.parsers import parse_markdown_to_ir
from uape_layout.schema import ImageNode
out=pathlib.Path('/tmp/fl/uape'); out.mkdir(exist_ok=True)
def spec(nodes, edges, direction="LR", extra=""):
    s=f"direction: {direction}\n" if direction else ""
    s+="nodes:\n"+"".join(f"  - {{id: {i}, label: {json.dumps(l, ensure_ascii=False)}}}\n" for i,l in nodes)
    if edges: s+="edges:\n"+"".join("  - {from: %s, to: %s%s}\n"%(e[0],e[1],", label: "+json.dumps(e[2],ensure_ascii=False) if len(e)>2 else "") for e in edges)
    return s+extra
def render(code):
    b=parse_markdown_to_ir(f"```fletcher\n{code}```\n")
    img=[x for x in b if isinstance(x,ImageNode)]
    if not img: raise RuntimeError("no figure: "+str([getattr(x,'summary',x.type) for x in b])+str([getattr(x,'stderr_excerpt','') for x in b])[:200])
    return unquote(img[0].asset_rel_path.split(',',1)[1])
N=lambda *a:[(x,x) for x in a]
chain=lambda n:(N(*[f"n{i}" for i in range(n)]),[(f"n{i}",f"n{i+1}") for i in range(n-1)])
cases=[ # claim, name, code, expect: 'render' or 'reject'
 ("YAML, direction LR","two nodes, one edge",spec(N("A","B"),[("A","B")]),'render'),
 ("direction may be omitted","no direction key",spec(N("A","B"),[("A","B")],direction=""),'render'),
 ("node labels","custom labels",spec([("A","Given V and I"),("B","Compute resistance")],[("A","B")]),'render'),
 ("edge labels","labelled edge",spec(N("A","B"),[("A","B","R = V/I")]),'render'),
 ("Telugu / Unicode labels","Telugu node and edge",spec([("A","విద్యుత్ ప్రవాహం"),("B","నిరోధం")],[("A","B","ఓమ్")]),'render'),
 ("branching and merging DAG","diamond",spec(N("A","B","C","D"),[("A","B","up"),("A","C","down"),("B","D","x"),("C","D","y")]),'render'),
 ("edges that skip layers","skip edge",spec(N("A","B","C"),[("A","B"),("B","C"),("A","C","skip")]),'render'),
 ("disconnected nodes allowed","no edges",spec(N("A","B","C"),[]),'render'),
 ("single node","one node",spec(N("A"),[]),'render'),
 ("long label","wrapping",spec([("A","A much longer node label that has to wrap inside its box"),("B","B")],[("A","B")]),'render'),
 ("fan-out of 4","one to four",spec(N("A","B","C","D","E"),[("A",x) for x in "BCDE"]),'render'),
 ("fan-out of 4 with labels","one to four, labelled",spec(N("A","B","C","D","E"),[("A",x,"to "+x) for x in "BCDE"]),'render'),
 ("chain within canvas","12-node chain",spec(*chain(12)),'render'),
 ("up to 60 nodes","14-node chain",spec(*chain(14)),'render'),
 ("up to 60 nodes","60-node chain",spec(*chain(60)),'render'),
 ("up to 60 nodes","60 nodes in 3 layers",spec(N(*[f"n{i}" for i in range(60)]),[(f"n{i}",f"n{i+20}") for i in range(40)]),'render'),
 ("over 60 nodes rejected","61 nodes",spec(N(*[f"n{i}" for i in range(61)]),[]),'reject'),
 ("over 120 edges rejected","121 edges",spec(N(*[f"n{i}" for i in range(30)]),[(f"n{i}",f"n{j}") for i in range(10) for j in range(10,23)][:121]),'reject'),
 ("only LR","direction TB",spec(N("A","B"),[("A","B")],direction="TB"),'reject'),
 ("no cycles","A-B-A",spec(N("A","B"),[("A","B"),("B","A")]),'reject'),
 ("no cycles","self loop",spec(N("A"),[("A","A")]),'reject'),
 ("no parallel edges","duplicate edge",spec(N("A","B"),[("A","B"),("A","B")]),'reject'),
 ("edges must reference declared nodes","unknown target",spec(N("A"),[("A","Z")]),'reject'),
 ("unique node ids","duplicate id",spec([("A","x"),("A","y")],[]),'reject'),
 ("strict schema","unknown top-level key",spec(N("A"),[],extra="theme: dark\n"),'reject'),
 ("strict schema","unknown node key","nodes:\n  - {id: A, label: A, color: red}\n",'reject'),
 ("strict schema","unknown edge key","nodes:\n  - {id: A, label: A}\n  - {id: B, label: B}\nedges:\n  - {from: A, to: B, style: dashed}\n",'reject'),
 ("label required","missing label","nodes:\n  - {id: A}\n",'reject'),
 ("nodes required","empty node list","nodes: []\n",'reject'),
 ("safe YAML","python object tag","nodes: !!python/object/apply:os.system ['id']\n",'reject'),
]
res=[]
for i,(claim,name,code,exp) in enumerate(cases,1):
    try: svg=render(code); got='render'; note=''; (out/f'U{i:02d}.svg').write_text(svg)
    except Exception as e: got='reject'; note=f"{type(e).__name__}: {str(e)[:200]}"
    res.append(dict(id=f'U{i:02d}',claim=claim,name=name,expect=exp,got=got,status='WORKS' if got==exp else 'FAILS',note=note,code=code))
try: a=render(cases[5][2]); b=render(cases[5][2]); res.append(dict(id=f'U{len(res)+1:02d}',claim='deterministic output',name='same spec twice',expect='render',got='render',status='WORKS' if a==b else 'FAILS',note='byte-identical' if a==b else 'differs',code=''))
except Exception as e: print(e)
# random VALID graphs (acyclic, no parallel edges, short labels)
stats={}
for label in (False,True):
    rng=random.Random(7); ok=0; why={}
    for t in range(300):
        n=rng.randint(3,8); ids=[f"n{i}" for i in range(n)]
        pairs=[(ids[i],ids[j]) for i in range(n) for j in range(i+1,n)]
        edges=rng.sample(pairs, min(len(pairs), rng.randint(n-1, n+1)))
        try: render(spec(N(*ids), [(a,b,"yes") for a,b in edges] if label else edges)); ok+=1
        except Exception as e:
            k=re.sub(r"'n\d'","'X'",str(e))[:90]; why[k]=why.get(k,0)+1
    stats['with labels' if label else 'without labels']=dict(total=300,rendered=ok,reasons=why)
json.dump(dict(cases=res,random=stats),open('/tmp/fl/uape.json','w'),indent=1,ensure_ascii=False)
for r in res:
    if r['status']!='WORKS' or r['expect']=='render' and r['got']!='render': print(r['id'],r['claim'],'|',r['name'],'|',r['status'],r['note'])
import collections; print(collections.Counter(r['status'] for r in res))
print(json.dumps(stats,indent=1))
