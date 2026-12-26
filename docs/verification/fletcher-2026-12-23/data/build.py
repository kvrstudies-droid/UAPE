import json, os, pathlib, typst, io, shutil, collections
from PIL import Image
REPO=pathlib.Path(os.environ.get('UAPE_REPO_ROOT', '/home/user/UAPE'))
T=pathlib.Path(os.environ.get('FL_ROOT', '/tmp/fl')); O=REPO/'docs/verification/fletcher-2026-12-23'; (O/'data').mkdir(parents=True,exist_ok=True); pk=str(T/'pk/packages')
FONTS=[str(REPO/'fonts')]
R=json.load(open('results.json')); U=json.load(open('upstream.json')); V=json.load(open('uape.json')); G=json.load(open('gal.json'))
exec(open('run.py').read().split("names=typst.query")[0].replace("def comp","def _c"))
PRE='#set page(width:auto,height:auto,margin:5pt,fill:white)\n#set text(10pt, font:("Libertinus Serif","Noto Sans Telugu"))\n#import "@preview/fletcher:0.6.0" as fletcher: diagram, node, edge, cetz\n'
def png(body,path,ppi=110,root=str(T)):
    f=T/'_t.typ'; f.write_text(body); x=typst.compile(str(f),package_path=pk,package_cache_path=pk,format='png',ppi=ppi,font_paths=FONTS)
    pathlib.Path(path).write_bytes(x[0] if isinstance(x,list) else x)
c=next(r for r in R if r['id']=='C059'); png(PRE+'#'+c['a'],T/'probes/C059a.png')
# gallery
(T/'galimg').mkdir(exist_ok=True); gal=[]
for f in sorted((T/'src/docs/gallery').glob('*.typ')):
    x=typst.compile(str(f),root=str(T/'src'),package_path=pk,package_cache_path=pk,format='png',ppi=110,font_paths=FONTS)
    p=T/f'galimg/{f.stem}.png'; p.write_bytes(x[0] if isinstance(x,list) else x); im=Image.open(p).convert('RGB'); from PIL import ImageChops as C; bb=C.difference(im,Image.new('RGB',im.size,im.getpixel((0,0)))).getbbox(); im.crop((bb[0]-4,bb[1]-4,bb[2]+4,bb[3]+4)).save(p); gal.append(f.stem)
def size(p,mw,mh):
    w,h=Image.open(p).size; w,h=w*72/110,h*72/110; s=min(1,mw/w,mh/h); return f'width:{w*s:.1f}pt'
def q(s): return json.dumps(str(s),ensure_ascii=False).replace('\\t',' ')
def clean(n):
    n=n.split("['', ")[-1].strip(chr(39)+chr(34)+']')
    return n.split('Error: ')[-1][:150]
def t(s): return f'#{q(s)}'
def code(s): return f'#raw(block:true, lang:"typ", {json.dumps(s,ensure_ascii=False)})'
S=collections.Counter(r['status'] for r in R); UC=collections.Counter(r['status'] for r in U); 
VC=collections.Counter(r['status'] for r in V['cases'])
rnd=V['random']; nl=rnd['without labels']['rendered']; wl=rnd['with labels']['rendered']
o=[r'''#set page(paper:"a4", margin:14mm, numbering:"1")
#set text(9.5pt, font:("Libertinus Serif","Noto Sans Telugu"))
#set heading(numbering:"1.")
#show heading: set block(above:12pt, below:8pt)
#show raw.where(block:true): it => block(fill:luma(245), inset:5pt, width:100%, text(8pt,it))
#set table(stroke:.4pt+luma(170), inset:4pt)
#import "@preview/fletcher:0.6.0" as fletcher: diagram, node, edge, cetz
#let ok = text(fill:rgb("#176b2c"), weight:"bold")[WORKS]
#let noeff = text(fill:rgb("#b00020"), weight:"bold")[NO EFFECT]
#let unclear = text(fill:rgb("#9a5b00"), weight:"bold")[UNCLEAR]
#let bad = text(fill:rgb("#b00020"), weight:"bold")[FAILS]
''']
a=o.append
a('= Fletcher verification report\n')
a('Subject: *Fletcher 0.6.0* (Typst diagram package by Jollywatt, tag v0.6.0, commit c53bde2), with CeTZ 0.5.3 and oxifmt 1.0.0, Typst compiler 0.15.0. Date: 2026-12-23.\n\n')
a('#block(fill:rgb("#fff4d6"), inset:8pt, width:100%)[*Verdict: Fletcher does not keep every documented promise.* Its main features work in the tests below, but there are reproducible defects (section 2). UAPE\'s own `fletcher` fence is a different, much smaller renderer and is reported separately (section 3).]\n')
a(f'''#table(columns:(1fr,auto), [*Check*],[*Result*],
[Own capability probes ({len(R)})],[{S["WORKS"]} work, {S["NO_EFFECT"]} have no effect, {S["FAILS"]} fails to compile],
[Developer's test suite ({len(U)} tests, {sum(r["pages"] for r in U)} pages)],[{UC["PASS"]} pixel match, {UC["DIFF"]} differ slightly, {UC["COMPILES_NO_REF"]} compile without a reference, {UC["COMPILE_ERROR"]} compile errors],
[Gallery, manual and README examples ({len(G)})],[{sum(x[1]=="OK" for x in G)} compile],
[UAPE fence cases ({len(V["cases"])})],[{VC["WORKS"]} behave as expected, {VC["FAILS"]} fail],
[UAPE fence, 300 random small valid graphs],[{nl} rendered without labels, {wl} with labels])\n''')
a('''*What "works" means for a probe:* it compiles and its output differs from a control without the feature; some probes also assert a measured size. All probe images were also looked over by eye on contact sheets. That is weaker than comparing each image with a specification, and it cannot show that every parameter combination is correct.

= Defects found, with live reproductions
Everything in the boxes below is compiled by Fletcher while this PDF is built.
''')
def pair(title, expl, left, lcode, right, rcode):
    a(f'== {title}\n{expl}\n#grid(columns:(1fr,1fr), gutter:8pt, [*{left}*\n{code(lcode)}\n#align(center, {lcode})], [*{right}*\n{code(rcode)}\n#align(center, {rcode})])\n')
def base(x): return f'diagram(spacing:2cm, {x} node((0,0),[A]), edge((0,0),(1,0),(1,1),"->"), node((1,1),[B]))'
pair('D1. Some diagram-wide defaults are silently ignored',
 '`diagram` documents that node and edge styles can be given as `node-*` / `edge-*` arguments. `edge-mark-scale`, `edge-miter-limit` and `node-fit-cell` produce identical output to not setting them, with no warning. `edge-label-sep` does the same, although `label-sep` is not in the edge style table, so that one is a weaker claim. Likely root cause (from reading the source): `split-style-argument` in `src/parsing.typ` does not list these hyphenated names as compounds, so `edge-mark-scale` is read as `edge.mark.scale`.',
 'Diagram argument: arrowhead unchanged', base('edge-mark-scale:4,'), 'set-style: arrowhead scaled', base('cetz.draw.set-style(edge:(mark-scale:4)),'))
a('== D2. `octagon` rejects a length for `truncate`\nThe source documents `truncate` as "number, length". A number works. A length stops compilation with *cannot add length and float* (`src/shapes.typ`, lines 494–495), so it cannot be shown live.\n')
a(code('diagram(node((0,0), [Shape], stroke: .5pt, shape: "octagon", truncate: 12pt))'))
a('Number form, which works:\n#align(center, diagram(node((0,0), [Shape], stroke:.5pt, shape:"octagon", truncate:1)))\n')
wd=lambda w: f'diagram(debug:"grid.cells", spacing:0pt, node((0,0),[a],weight:{w}), node((1,0),[b]), node((0,1),[wwwwwwww]), node((1,1),[wwwwwwww]))'
pair('D3. Node `weight` does nothing','`weight` is documented on `node`, but the line that would pass it on is commented out (`// weight: options.weight,`, `src/nodes.typ` line 408).','weight: 0',wd(0),'weight: 100 (identical)',wd(100))
a('== D4 (minor). The string form of `decorate` fails as a diagram default\nPer edge, `decorate: "wave"` works. As `edge-decorate: "wave"` or through `set-style`, compilation stops with *cannot access fields on type string*. The dictionary form works:\n')
a(code('diagram(edge-decorate: (kind: "wave"), ...)   // works'))
a('#align(center, diagram(spacing:2cm, edge-decorate:(kind:"wave"), node((0,0),[A]), edge("->"), node((1,0),[B])))\n')
a('= UAPE `fletcher` fence (not the Fletcher library)\nThis fence takes YAML and is drawn by UAPE\'s own code (`markdown_figures.py`, `fletcher_routing.py`). The promises tested are those in the author protocol (branch `arena/b2f3179e-uape`): left-to-right DAGs, no cycles, no parallel edges, edges reference declared nodes; plus the parser limits of 60 nodes and 120 edges.\n\n')
a(f'*Fixed since the first run.* Random small graphs rendering: 147/300 and 134/300 (unlabelled, labelled) before, *{nl}/300 and {wl}/300* now. Detached fan-out labels (case U12) are fixed.\n\n*Still open.* The advertised cap is 60 nodes, but the longest straight chain that renders is *13 nodes*; wide graphs are also scaled down until their text is small.\n')
a('#table(columns:(auto,1.3fr,1.3fr,auto,2fr), [*ID*],[*Promise*],[*Case*],[*Result*],[*Message*],\n')
for r in V['cases']:
    a(f'[{r["id"]}],[{t(r["claim"])}],[{t(r["name"])}],{ {"WORKS":"ok","UNCLEAR":"unclear"}.get(r["status"],"bad")},[#text(7.5pt, {q(clean(r["note"]))})],\n')
a(')\n== Rendered fence examples with their input\n')
a('#grid(columns:(1fr,1fr), gutter:10pt,\n')
for r in V['cases']:
    f=T/f'uape/{r["id"]}.svg'
    if r['id'] in ('U01','U03','U04','U05','U06','U07','U10','U12'):
        a(f'block(breakable:false, width:100%)[*{r["id"]}* {t(r["name"])}\n#raw(block:true, lang:"yaml", {json.dumps(r["code"],ensure_ascii=False)})\n#align(center, image("uape/{r["id"]}.svg", width:100%, height:45mm, fit:"contain"))],\n')
a(')\n= Developer test suite\nRun at 144 ppi against the reference images in the repository (Typst 0.15.0; 0.15.2 gave the same counts). The differing tests differ on at most 0.13% of pixels and viewed crops looked like antialiasing. They are still listed as differences, not passes.\n')
a('#table(columns:(1.3fr,auto,2.7fr), [*Test*],[*Result*],[*Detail*],\n')
for r in U: a(f'[{t(r["test"])}],[{t({"PASS":"match","DIFF":"differs","COMPILES_NO_REF":"compiles, no reference"}.get(r["status"],r["status"]))}],[#text(7.5pt,{q(r.get("detail",""))})],\n')
a(')\n= Developer gallery, compiled here\n#grid(columns:(1fr,1fr), gutter:10pt,\n')
for n in gal: a(f'block(breakable:false,width:100%)[*{n}*\n#align(center, image("galimg/{n}.png", {size(T/f"galimg/{n}.png",245,190)}))],\n')
a(f')\n= Every capability probe ({len(R)})\nEach card: ID, result, what was tested, and the output produced. The exact Typst input for every ID is in `data/results.json`.\n')
cats=[]
for r in R:
    if r['cat'] not in cats: cats.append(r['cat'])
a('#table(columns:(2fr,auto,auto,auto), [*Category*],[*Probes*],[*Work*],[*Do not work*],\n')
for k in cats:
    g=[r for r in R if r['cat']==k]; w=sum(r['status']=='WORKS' for r in g); a(f'[{t(k)}],[{len(g)}],[{w}],[{len(g)-w}],\n')
a(')\n')
for k in cats:
    a(f'== {t(k)}\n#grid(columns:(1fr,1fr,1fr,1fr), gutter:4pt,\n')
    for r in [r for r in R if r['cat']==k]:
        p=T/f'probes/{r["id"]}a.png'
        if r.get('expect_error'): body=f'#text(7pt,{q(r["note"][:110])})'
        elif p.exists(): body=f'#image("probes/{r["id"]}a.png", {size(p,112,52)})'
        else: body=f'#text(7pt, fill:rgb("#b00020"), {q(r["note"][:110])})'
        st={'WORKS':'ok','NO_EFFECT':'noeff'}.get(r['status'],'bad')
        a(f'block(breakable:false, width:100%, height:80pt, stroke:.4pt+luma(180), inset:3pt, clip:true)[#text(7pt)[*{r["id"]}* #{st} \\ {t(r["name"][:60])}]\n#align(center)[{body}]],\n')
    a(')\n')
a('''= Not verified, and limits
- Parameter *combinations* are not exhaustive; most features were probed one at a time.
- Probe results prove an effect, not that the geometry is correct to specification.
- Only Typst 0.15.0 and 0.15.2 were tried. Older compilers, HTML export, PDF/A and print output were not tested.
- The documentation website was not tested; the manual source compiles.
- The registry package `fletcher-pkg` in UAPE is not installed and was not tested.
- The Fletcher library was not modified. UAPE's renderer was fixed after the first run.
''')
(T/'report.typ').write_text(''.join(o))
typst.compile(str(T/'report.typ'),output=str(O/'fletcher-verification.pdf'),root=str(T),package_path=pk,package_cache_path=pk,font_paths=FONTS)
for f in ['probes.py','run.py','run_upstream.py','uape.py','results.json','upstream.json','uape.json','gal.json','build.py']: shutil.copy(T/f,O/'data'/f)
import pymupdf
d=pymupdf.open(O/'fletcher-verification.pdf'); print('pages',len(d), O.joinpath('fletcher-verification.pdf').stat().st_size)
for i,pg in enumerate(d): pg.get_pixmap(dpi=50).save(T/f'pg{i+1:02d}.png')
n=len(d)
for k in range(0,n,8):
    S=Image.new('RGB',(1680,1170),'#888')
    for j in range(k,min(k+8,n)):
        im=Image.open(T/f'pg{j+1:02d}.png'); S.paste(im,(((j-k)%4)*420,((j-k)//4)*585))
    S.save(T/f'view{k//8}.png')
print(UC,S if 0 else '')
