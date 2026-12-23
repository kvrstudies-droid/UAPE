"""One probe per documented Fletcher 0.6.0 capability: (id, category, name, feature, control, assertion)."""
P = []
def add(cat, name, a, b=None, check=None):
    P.append(dict(id=f"C{len(P)+1:03d}", cat=cat, name=name, a=a, b=b, check=check))

# ---- helpers (strings of Typst code) ----
def E(args="", d=""):   # two nodes + one edge
    return f'diagram(spacing:2.6cm,{d} node((0,0),[A]), edge({args}), node((1,0),[B]))'
def Ec(args="", d=""):  # curved-friendly: room above and below
    return f'diagram(spacing:2.6cm, node-stroke:.4pt,{d} node((0,0),[A]), edge({args}), node((1,0),[B]))'
def N(args="", d="", body="[Node]"):
    return f'diagram(node-stroke:.6pt,{d} node((0,0),{body},{args}))'
def M(expr):            # measured assertion
    return expr
W = "measure({}).width"; H = "measure({}).height"
def wider(a,b):  return f"{W.format(a)} > {W.format(b)}"
def taller(a,b): return f"{H.format(a)} > {H.format(b)}"

# ---- 1. diagrams and layout ----
two = lambda s: f'diagram({s} node((0,0),[A]), node((1,1),[B]), edge((0,0),(1,1),"->"))'
add("Diagram","spacing (single length)", two("spacing:2cm,"), two("spacing:5mm,"), wider(two("spacing:2cm,"),two("spacing:5mm,")))
add("Diagram","spacing (column, row) pair", two("spacing:(3cm,3mm),"), two("spacing:(3mm,3cm),"), wider(two("spacing:(3cm,3mm),"),two("spacing:(3mm,3cm),"))+" and "+taller(two("spacing:(3mm,3cm),"),two("spacing:(3cm,3mm),")))
add("Diagram","spacing (bare number)", two("spacing:2,"), two("spacing:.3,"), wider(two("spacing:2,"),two("spacing:.3,")))
for ax in ["(ltr,btt)","(rtl,ttb)","(rtl,btt)","(ttb,ltr)","(ttb,rtl)","(btt,ltr)","(btt,rtl)"]:
    g = lambda x: f'diagram({x} spacing:1cm, node((0,0),[O]), node((1,0),[u]), node((0,2),[v]), edge((0,0),(1,0),"->"), edge((0,0),(0,2),"=>"))'
    add("Diagram",f"axes: {ax}", g(f"axes:{ax},"), g(""))
add("Diagram","flexigrid: columns grow to widest node",'diagram(spacing:4mm, node((0,0),[a very wide node body]), node((1,0),[B]))','diagram(spacing:4mm, node((0,0),[a]), node((1,0),[B]))',
    wider('diagram(spacing:4mm, node((0,0),[a very wide node body]), node((1,0),[B]))','diagram(spacing:4mm, node((0,0),[a]), node((1,0),[B]))'))
add("Diagram","fractional coordinates",'diagram(spacing:1cm, node((0,0),[0]), node((2,0),[2]), node((0.5,1),[0.5]), edge((0,0),(0.5,1),"->"))','diagram(spacing:1cm, node((0,0),[0]), node((2,0),[2]), node((1,1),[0.5]), edge((0,0),(1,1),"->"))')
add("Diagram","negative coordinates",'diagram(spacing:1cm, node((-1,-1),[-1,-1]), node((1,1),[1,1]), edge((-1,-1),(1,1),"->"))','diagram(spacing:1cm, node((0,0),[-1,-1]), node((1,1),[1,1]), edge((0,0),(1,1),"->"))')
add("Diagram","physical (length) coordinates",'diagram(node((0mm,0mm),[A]), node((30mm,10mm),[B]), edge((0mm,0mm),(30mm,10mm),"->"))','diagram(node((0mm,0mm),[A]), node((12mm,0mm),[B]), edge((0mm,0mm),(12mm,0mm),"->"))')
add("Diagram","polar (angle, length) coordinates",'diagram({node((0,0),[O],name:<o>); for i in range(6) { node((rel:(i*60deg,12mm),to:"o"),[#i]) }})','diagram(node((0,0),[O]))')
add("Diagram","relative coordinate (rel:, to:)",'diagram(node((0,0),[O],name:<o>), node((rel:(2cm,1cm),to:<o>),[R]))','diagram(node((0,0),[O],name:<o>), node((rel:(1cm,0cm),to:<o>),[R]))')
add("Diagram","interpolating coordinate (a, 50%, b)",'diagram(spacing:2cm, node((0,0),[A],name:<a>), node((2,1),[B],name:<b>), node((<a>,30%,<b>),[m]))','diagram(spacing:2cm, node((0,0),[A],name:<a>), node((2,1),[B],name:<b>), node((<a>,70%,<b>),[m]))')
add("Diagram","named nodes referenced by label",'diagram(spacing:1cm, node((0,0),[A],<a>), node((1,1),[B],<b>), edge(<a>,"->",<b>))','diagram(spacing:1cm, node((0,0),[A],<a>), node((1,1),[B],<b>))')
add("Diagram","anchor coordinates (name.east)",'diagram(spacing:2cm, node((0,0),[AAAA],<a>,stroke:.5pt), node((1,1),[B],<b>), edge(<a.north-east>,"->",<b.south-west>, snap-to:none))','diagram(spacing:2cm, node((0,0),[AAAA],<a>,stroke:.5pt), node((1,1),[B],<b>), edge(<a>,"->",<b>))')
add("Diagram","math mode (& and line breaks)",'diagram(spacing:1cm, $ A & B \\ C & D $)','diagram(spacing:1cm, $ A $)', wider('diagram(spacing:1cm, $ A & B \\ C & D $)','diagram(spacing:1cm, $ A $)'))
add("Diagram","math mode with in-math edges",'{ let hom = edge.with(in-math:true); diagram(spacing:1.5cm, $ G hom(f,->) hom("d",pi,->>) & H \\ K $) }','diagram(spacing:1.5cm, $ G & H \\ K $)')
for k,v in [("node-fill","blue.lighten(60%)"),("node-stroke","1.5pt+red"),("node-inset","14pt"),("node-outset","6pt"),("node-corner-radius","8pt"),("node-shape",'"diamond"'),("node-extrude","(0,3)")]:
    st = "" if k=="node-stroke" else "node-stroke:.6pt,"
    g = lambda x: f'diagram(spacing:2cm,{st}{x} node((0,0),[Wide body]), edge("->"), node((1,0),[B]))'
    add("Diagram defaults",f"diagram default {k}", g(f"{k}:{v},"), g(""))
line='diagram(spacing:2cm,{} edge((0,0),(1,0),(1,1),"->",[x]))'
for k,v in [("edge-stroke","2pt+red"),("edge-stroke-thickness","3pt"),("edge-corner-radius","8pt"),("edge-extrude","(-3,3)"),("mark-scale","220%"),("edge-mark-scale","220%"),("edge-label-sep","14pt")]:
    add("Diagram defaults",f"diagram default {k}", line.format(f"{k}:{v},"), line.format(""))
x='diagram(spacing:1.6cm,{} edge((0,0),(1,1),stroke:3pt), edge((0,1),(1,0),"crossing"))'
add("Diagram defaults","diagram default edge-crossing-thickness", x.format("edge-crossing-thickness:12,"), x.format(""))
sharp='diagram(spacing:1.6cm, edge-join:"miter",{} edge((0,0),(2,0),(0,1),stroke:10pt,corner-radius:5pt))'
add("Diagram defaults","diagram default edge-miter-limit", sharp.format("edge-miter-limit:1,"), sharp.format(""))
tri='diagram(spacing:1mm,{} node((0,0),[Zero],shape:"triangle",stroke:.6pt), node((1,0),[B]))'
add("Diagram defaults","diagram default node-fit-cell", tri.format("node-fit-cell:0,"), tri.format(""))
add("Diagram","max-layout-iterations accepted",'diagram(max-layout-iterations:40, spacing:1cm, node((0,0),[A]), node((0.5,1),[B]), node((1,0),[C]))','diagram(node((0,0),[A]))')
for dbg in ["true",'"grid"','"grid.coords"','"grid.cells"','"grid.lines"','"grid.xy"','"grid.iters"',"2"]:
    add("Debug",f"debug: {dbg}", f'diagram(debug:{dbg}, spacing:1cm, node((0,0),[A]), node((1,1),[BB]), edge((0,0),(1,1),"->"))', 'diagram(spacing:1cm, node((0,0),[A]), node((1,1),[BB]), edge((0,0),(1,1),"->"))')
for dbg in ["node.origin","node.inset","node.body","node.outset","node.bounds","node.cell"]:
    add("Debug",f'debug: "{dbg}"', N(f'debug:"{dbg}", outset:4pt, shape:"hexagon"'), N('outset:4pt, shape:"hexagon"'))
for dbg in ["edge.label","edge.snap","edge.snap.from","edge.snap.to"]:
    add("Debug",f'debug: "{dbg}"', E(f'"->",[f],debug:"{dbg}"',"node-stroke:.5pt, node-outset:5pt,"), E('"->",[f]',"node-stroke:.5pt, node-outset:5pt,"))

# ---- 2. nodes ----
add("Node","content body",'diagram(node((0,0),[*Bold* _text_ $x^2$]))','diagram(node((0,0),[x]))')
add("Node","Telugu / Unicode body",'diagram(node((0,0),[ధృవీకరణ → αβγ]))','diagram(node((0,0),[x]))')
add("Node","fill", N("fill:yellow"), N(""))
add("Node","gradient fill", N("fill:gradient.linear(red,blue)"), N("fill:red"))
add("Node","stroke (paint, thickness, dash)", N('stroke:(paint:blue,thickness:2pt,dash:"dashed")'), N(""))
add("Node","stroke: none", N("stroke:none"), N(""))
add("Node","inset", N("inset:20pt"), N(""), wider(N("inset:20pt"),N("")))
add("Node","outset (edge stops short of node)", E('"->"','node-stroke:.6pt, node-outset:14pt,'), E('"->"','node-stroke:.6pt,'))
add("Node","extrude (double stroke)", N("extrude:(0,4)"), N(""))
add("Node","explicit width and height", N("width:4cm, height:2cm"), N(""), wider(N("width:4cm, height:2cm"),N(""))+" and "+taller(N("width:4cm, height:2cm"),N("")))
add("Node",'width: "body" inside spanned cell','diagram(node-stroke:.6pt, node((0,0),[wwwwwwwwwwww]), node((0,1),[s], width:"body", colspan:1))','diagram(node-stroke:.6pt, node((0,0),[wwwwwwwwwwww]), node((0,1),[s], width:"cell"))')
add("Node",'height: "cell" fills the row','diagram(node-stroke:.6pt, node((0,0),[a\\ b\\ c\\ d]), node((1,0),[s], height:"cell"))','diagram(node-stroke:.6pt, node((0,0),[a\\ b\\ c\\ d]), node((1,0),[s]))')
add("Node","radius (circle inferred)", N("radius:1.5cm"), N(""), taller(N("radius:1.5cm"),N("")))
add("Node","corner-radius", N("corner-radius:9pt"), N(""))
add("Node","automatic shape: short body = circle, long = rectangle", N("",body="[A]"), N('shape:"rect"',body="[A]"))
for s in ["rect","circle","ellipse","pill","parallelogram","keystone","diamond","triangle","house","chevron","hexagon","octagon","cylinder"]:
    add("Shape",f"shapes.{s}", N(f'shape:"{s}", fill:aqua.lighten(60%)', body="[Shape]"), N(f'shape:"{"pill" if s=="rect" else "rect"}", fill:aqua.lighten(60%)', body="[Shape]"))
for s in ["rect","diamond","pill","hexagon"]:
    add("Shape",f'shape given as string "{s}"', N(f'shape:"{s}"', body="[Shape]"), N(f'shape:"{"pill" if s=="rect" else "rect"}"', body="[Shape]"))
for s,o in [("parallelogram","flip:true"),("parallelogram","angle:40deg"),("keystone","dir:bottom"),("keystone","angle:35deg"),("triangle","dir:bottom"),("triangle","angle:40deg"),("triangle","aspect:3"),("house","dir:left"),("house","angle:30deg"),("chevron","dir:left"),("chevron","angle:30deg"),("hexagon","angle:45deg"),("octagon","truncate:12pt"),("octagon","truncate:1"),("cylinder","tilt:20deg"),("cylinder","rings:(0pt,6pt)")]:
    add("Shape option",f"{s} {o}", N(f'shape:"{s}", {o}', body="[Shape]"), N(f'shape:"{s}"', body="[Shape]"))
add("Node","fit (tightness of shape around body)", N('shape:"diamond", fit:1', body="[Wide body text]"), N('shape:"diamond", fit:0', body="[Wide body text]"), wider(N('shape:"diamond", fit:1', body="[Wide body text]"),N('shape:"diamond", fit:0', body="[Wide body text]")))
add("Node","fit-cell (shape size used by layout)",'diagram(spacing:2mm, node-stroke:.6pt, node((0,0),[Zero],shape:"triangle",fit-cell:0), node((1,0),[B]))','diagram(spacing:2mm, node-stroke:.6pt, node((0,0),[Zero],shape:"triangle",fit-cell:1), node((1,0),[B]))')
add("Node","body align() inside large node", N("width:4cm,height:2cm", body="align(top+left)[TL]"), N("width:4cm,height:2cm", body="[TL]"))
g = lambda al: f'diagram(node-stroke:.6pt, spacing:2mm, node((0,0),[wwwwwwwwwwwwww\\ \\ \\ ]), node((0,1),[x],align:{al}))'
add("Node","align: node position within its cell", g("left"), g("right"))
add("Node","name: argument", 'diagram(spacing:1cm, node((0,0),[A],name:<q>), node((1,0),[B]), edge(<q>,"->",(1,0)))','diagram(spacing:1cm, node((0,0),[A],name:<q>), node((1,0),[B]))')
add("Node","weight (influence on cell sizing)",'diagram(debug:"grid.cells", spacing:0pt, node((0,0),[a]), node((1,0),[b]), node((0.5,1),[wwwwwwwwwwwwwwww],weight:0))','diagram(debug:"grid.cells", spacing:0pt, node((0,0),[a]), node((1,0),[b]), node((0.5,1),[wwwwwwwwwwwwwwww],weight:1))')
g = lambda x: f'diagram(node-stroke:.6pt, spacing:8mm, node((0,0),[a],<a>), node((1,1),[b],<b>), {x})'
add("Node","enclose other nodes", g('node(enclose:(<a>,<b>), stroke:teal, fill:teal.transparentize(85%), inset:8pt)'), g(''))
add("Node","enclose with a label body", g('node(enclose:(<a>,<b>), align(top+right)[group], stroke:teal, inset:12pt)'), g('node(enclose:(<a>,<b>), stroke:teal, inset:12pt)'))
add("Node","nested enclose", g('node(enclose:(<a>,<b>), stroke:red, inset:4pt, name:<g>), node(enclose:(<g>,), stroke:blue, inset:8pt)'), g('node(enclose:(<a>,<b>), stroke:red, inset:4pt)'))
add("Node","snap: false (edge ignores node)", 'diagram(node-stroke:.6pt, spacing:2cm, node((0,0),[AAAA],snap:false), edge("->"), node((1,0),[BBBB]))','diagram(node-stroke:.6pt, spacing:2cm, node((0,0),[AAAA]), edge("->"), node((1,0),[BBBB]))')
add("Node","layer (draw order)", 'diagram(node((0,0),[1111],fill:red,radius:9mm,layer:1), node((0.3,0),[2222],fill:aqua,radius:9mm,layer:0))','diagram(node((0,0),[1111],fill:red,radius:9mm,layer:0), node((0.3,0),[2222],fill:aqua,radius:9mm,layer:1))')
grid = 'diagram(node-stroke:.6pt, spacing:3mm, node((0,0),[aaaa]), node((1,0),[bbbb]), node((2,0),[cccc]), {})'
add("Node","colspan", grid.format('node((0,1),[span],colspan:3)'), grid.format('node((0,1),[span])'))
add("Node","rowspan", grid.format('node((0,1),[x]), node((0,2),[y]), node((1,1),[tall],rowspan:2)'), grid.format('node((0,1),[x]), node((0,2),[y]), node((1,1),[tall])'))
add("Node","fractional colspan", grid.format('node((0,1),[span],colspan:2.5)'), grid.format('node((0,1),[span],colspan:2)'))
add("Node","negative colspan (span leftwards)", grid.format('node((2,1),[span],colspan:-3)'), grid.format('node((2,1),[span],colspan:3)'))

# ---- 3. edge geometry ----
add("Edge","straight edge between nodes", E(''), 'diagram(spacing:2.6cm, node((0,0),[A]), node((1,0),[B]))')
add("Edge","multi-vertex polyline", E('(0,0),(0.5,0.6),(1,0),"->"'), E('"->"'))
add("Edge","vertices: argument", E('vertices:((0,0),(0.5,0.6),(1,0))'), E(''))
add("Edge",'relative strings "d,r,u"', E('"d,r,u","->"'), E('"->"'))
for d in ["u","n","t","d","s","b","l","w","r","e","ne","sw"]:
    add("Edge",f'direction shorthand "{d}"', f'diagram(node((0,0),[o]), edge("{d}","->"), node((0,0),[o]))' if False else f'diagram(spacing:1cm, node((0,0),[o]), edge((0,0),"{d}","->"), node((2,2),[z]), node((-2,-2),[y]))', 'diagram(spacing:1cm, node((0,0),[o]), node((2,2),[z]), node((-2,-2),[y]))')
add("Edge","implicit / auto endpoints",'diagram(spacing:1cm, edge((-1,0),"~>"), node((0,0),[A]), edge("->"), node((1,0),[B]), edge("->",(2,0)))','diagram(spacing:1cm, node((0,0),[A]), node((1,0),[B]))')
add("Edge","arc: bend angle", Ec('"->",bend:45deg'), Ec('"->"'))
add("Edge","arc: negative bend angle", Ec('"->",bend:-45deg'), Ec('"->",bend:45deg'))
add("Edge","arc: bend as length (sagitta)", Ec('"->",bend:8mm'), Ec('"->"'))
for l in ["right","-45deg","90deg","top","bottom","left"]:
    add("Edge",f"loop: {l}", f'diagram(node((0,0),[A],radius:4mm,stroke:.5pt), edge((0,0),"->",loop:{l}))', 'diagram(node((0,0),[A],radius:4mm,stroke:.5pt))')
loop = 'diagram(node((0,0),[A],radius:5mm,stroke:.5pt), edge((0,0),"->",{}))'
add("Edge","loop size", loop.format("loop:top,size:14mm"), loop.format("loop:top"), taller(loop.format("loop:top,size:14mm"),loop.format("loop:top")))
add("Edge","loop fit", loop.format("loop:top,fit:1.4"), loop.format("loop:top,fit:0.6"))
for b in ["top","bottom+right"]:
    add("Edge",f"bow: {b}", loop.format(f"bow:{b}"), 'diagram(node((0,0),[A],radius:5mm,stroke:.5pt))')
add("Edge","bow size", loop.format("bow:top,size:16mm"), loop.format("bow:top"), taller(loop.format("bow:top,size:16mm"),loop.format("bow:top")))
add("Edge","bow angle", loop.format("bow:top,angle:110deg"), loop.format("bow:top"))
add("Edge","bow fit", loop.format("bow:top,fit:1.6"), loop.format("bow:top,fit:0.7"))
for k in ["from:90deg","to:-90deg","to:(45deg,60pt)","from:90deg,to:-90deg"]:
    add("Edge",f"Bezier {k}", Ec(f'"->",{k}'), Ec('"->"'))
add("Edge","Bezier through a point", Ec('"->",through:(0.5,0.6)'), Ec('"->"'))
corner = 'diagram(spacing:(2.4cm,1.4cm), node((0,0),[A]), edge((0,0),(1,1),"->",corner:{}), node((1,1),[B]))'
for c in ['"|-"','"-|"','"|-|"','"-|-"']:
    add("Edge",f"corner: {c}", corner.format(c), 'diagram(spacing:(2.4cm,1.4cm), node((0,0),[A]), edge((0,0),(1,1),"->"), node((1,1),[B]))')
add("Edge","custom path: function", 'diagram(spacing:1cm, edge((0,0),(1,1),(2,0),(3,1),"->",path: v => cetz.draw.hobby(..v)))','diagram(spacing:1cm, edge((0,0),(1,1),(2,0),(3,1),"->"))')
poly='diagram(spacing:1.4cm, edge((0,0),(1,0),(1,1),(2,1),"->",{}))'
add("Edge style","corner-radius on polyline", poly.format("corner-radius:12pt"), poly.format("corner-radius:0pt"))
jn='diagram(spacing:1.6cm, {{ cetz.draw.set-style(edge:({})); edge((0,0),(2,0),(0,1),stroke:10pt,corner-radius:5pt) }})'
add("Edge style",'join: "miter"', jn.format('join:"miter"'), jn.format('join:"round"'))
add("Edge style","bevel join (miter join + miter-limit)", jn.format('join:"miter",miter-limit:1'), jn.format('join:"miter",miter-limit:30'))
add("Edge style","stroke colour and thickness", E('"->",stroke:2pt+red'), E('"->"'))
for d in ["dashed","dotted","densely-dashed","loosely-dotted","dash-dotted"]:
    add("Edge style",f'dash: "{d}"', E(f'dash:"{d}"'), E(''))
add("Edge style","extrude (double line)", E('extrude:(-3,3)'), E(''))
add("Edge style","shift (parallel offset)", E('"->",shift:6pt'), E('"->"'))
add("Edge style","mark-scale", E('"->",mark-scale:250%'), E('"->"'))
for k in ["wave","zigzag","square","coil"]:
    add("Edge style",f'decorate: "{k}"', E(f'decorate:"{k}"'), E(''))
add("Edge style","decorate with amplitude/wavelength", E('decorate:(kind:"wave",amplitude:12,wavelength:20)'), E('decorate:"wave"'))
add("Edge style","shorten (number)", E('"->",shorten:20'), E('"->"'))
add("Edge style","shorten (length, one end)", E('"->",shorten:(6mm,0)'), E('"->"'))
add("Edge style","snap-to: none", 'diagram(node-stroke:.6pt, spacing:2cm, node((0,0),[AAAA]), edge((0,0),(1,0),"->",snap-to:(none,none)), node((1,0),[BBBB]))','diagram(node-stroke:.6pt, spacing:2cm, node((0,0),[AAAA]), edge((0,0),(1,0),"->"), node((1,0),[BBBB]))')
add("Edge style","snap-to a named node", 'diagram(node-stroke:.6pt, spacing:1.5cm, node((0,0),[A]), node((1,0),[BBBB],<big>,radius:9mm), edge((0,0),(1,0),"->",snap-to:(auto,none)))','diagram(node-stroke:.6pt, spacing:1.5cm, node((0,0),[A]), node((1,0),[BBBB],<big>,radius:9mm), edge((0,0),(1,0),"->"))')
add("Edge style",'snap-method: "move" vs "trim"', Ec('"->",bend:80deg,snap-method:"move"',"node-outset:8pt,"), Ec('"->",bend:80deg,snap-method:"trim"',"node-outset:8pt,"))
add("Edge style","outset", E('"->",outset:10pt',"node-stroke:.6pt,"), E('"->"',"node-stroke:.6pt,"))
add("Edge style","layer (draw order of edges)", 'diagram(spacing:1cm, edge((0,0),(1,1),stroke:5pt+red,layer:1), edge((0,1),(1,0),stroke:5pt+aqua,layer:0))','diagram(spacing:1cm, edge((0,0),(1,1),stroke:5pt+red,layer:0), edge((0,1),(1,0),stroke:5pt+aqua,layer:1))')
cr='diagram(spacing:1.6cm, edge((0,0),(1,1),"->"), edge((0,1),(1,0),"->",{}))'
add("Edge style","crossing: true", cr.format("crossing:true"), cr.format("crossing:false"))
add("Edge style",'"crossing" shorthand', cr.format('"crossing"'), cr.format("crossing:false"))
add("Edge style","crossing-fill", cr.format("crossing:true,crossing-fill:yellow"), cr.format("crossing:true"))
add("Edge style","crossing-thickness", cr.format("crossing:true,crossing-thickness:14"), cr.format("crossing:true"))
add("Edge","name: and reference to the edge path", 'diagram(spacing:2cm, edge((0,0),(1,0),"->",name:<e>), node((0.5,1),[n],<n>), edge(<n>,"->",<e>))','diagram(spacing:2cm, edge((0,0),(1,0),"->",name:<e>), node((0.5,1),[n],<n>))')
add("Edge","edge between two edges (2-cell)", 'diagram(spacing:2.4cm, node((0,0),[A]), node((1,0),[B]), edge((0,0),(1,0),"->",bend:40deg,name:<f>), edge((0,0),(1,0),"->",bend:-40deg,name:<g>), edge(<f>,"=>",<g>))','diagram(spacing:2.4cm, node((0,0),[A]), node((1,0),[B]), edge((0,0),(1,0),"->",bend:40deg), edge((0,0),(1,0),"->",bend:-40deg))')

# ---- 4. labels ----
lab = lambda x: E(f'"->",{x}', "node-stroke:.4pt,")
add("Label","positional content label", lab('[f]'), E('"->"',"node-stroke:.4pt,"))
add("Label","label: argument", lab('label:$g$'), E('"->"',"node-stroke:.4pt,"))
for p in ["0.2","80%","5mm"]:
    add("Label",f"label-pos: {p}", lab(f'[f],label-pos:{p}'), lab('[f]'))
add("Label","label-pos (segment.fraction)", poly.format('[f],label-pos:1.5'), poly.format('[f]'))
for s,o in [("left","right"),("right","left"),("center","left"),("top","bottom"),("bottom","top")]:
    add("Label",f"label-side: {s}", lab(f'[f],label-side:{s}'), lab(f'[f],label-side:{o}'))
add("Label","label-side as positional argument", lab('[f],right'), lab('[f],left'))
add("Label","label-sep", lab('[f],label-sep:14pt'), lab('[f]'))
add("Label","label-fill", lab('[f],label-side:center,label-fill:yellow'), lab('[f],label-side:center'))
add("Label","label-angle: fixed", lab('[rotated],label-angle:45deg'), lab('[rotated]'))
add("Label","label-angle: auto (follow edge)", 'diagram(spacing:2cm, edge((0,0),(1,1),"->",[along edge],label-angle:auto))','diagram(spacing:2cm, edge((0,0),(1,1),"->",[along edge]))')
add("Label","label-anchor", lab('[f],label-anchor:"west"'), lab('[f],label-anchor:"east"'))
add("Label","multiple labels per edge", lab('label:((body:[one],pos:30%),(body:[two],pos:70%,side:right))'), lab('[one]'))

# ---- 5. CeTZ integration and extension ----
cv = lambda x: f'cetz.canvas({{ import cetz.draw: *\n {x} }})'
add("CeTZ","node/edge directly in cetz.canvas", cv('node((0,0),[A],stroke:.5pt); node((2,0),[B]); edge((0,0),"->",(2,0))'), cv('node((0,0),[A])'))
add("CeTZ","flexigrid() inside a canvas", cv('fletcher.flexigrid({node((0,0),[Hello]); edge("->"); node((2,1),[There])})'), cv('node((0,0),[Hello])'))
add("CeTZ","set-style(node:, edge:)", cv('set-style(node:(fill:teal,stroke:1pt), edge:(stroke:2pt+red)); node((0,0),[A]); edge((0,0),"->",(2,0))'), cv('node((0,0),[A]); edge((0,0),"->",(2,0))'))
add("CeTZ","edge snaps to plain CeTZ objects", cv('circle((0,0),radius:.5,name:"c"); rect((2,-.4),(3,.4),name:"r"); edge("c","->","r")') if False else cv('circle((0,0),radius:.5,name:"c"); rect((2,-.4),(3,.4),name:"r"); edge((0,0),"->",(2.5,0),snap-to:("c","r"))'), cv('circle((0,0),radius:.5); rect((2,-.4),(3,.4)); edge((0,0),"->",(2.5,0),snap-to:(none,none))'))
add("CeTZ","wrap an existing CeTZ path with edge()", cv('edge(line((0,0),(1,1),(2,0)), ")==>", [wrapped])'), cv('line((0,0),(1,1),(2,0))'))
add("CeTZ","plain CeTZ object inside a diagram", 'diagram(spacing:1cm, node((0,0),[A],name:"a"), node((1,0),[B]), cetz.draw.polygon("a.north",6,radius:4pt,fill:red))','diagram(spacing:1cm, node((0,0),[A]), node((1,0),[B]))')
add("CeTZ","(uv:) and (xy:) coordinate systems", 'diagram(spacing:1cm, node((0,0),[A]), node((2,1),[B]), cetz.draw.line((uv:(0,0)),(uv:(2,1)),stroke:red))','diagram(spacing:1cm, node((0,0),[A]), node((2,1),[B]))')
add("CeTZ","cetz.draw.floating() excludes from bounds", 'diagram(node((0,0),[A]), cetz.draw.floating(edge((0,0),(2,0),"->")))', 'diagram(node((0,0),[A]), edge((0,0),(2,0),"->"))')
add("Extension","custom node shape", '{ let star = cetz.draw.set-style(node:(star:(sides:5,spike-size:.4,draw: node => { let r = calc.max(..node.size)/2; cetz.draw.n-star((0,0), node.style.sides, angle:-90deg, inner-radius:r, radius:r+node.style.spike-size, name:"node") }))); diagram(node-stroke:1pt, star, node((0,0),[Star],shape:"star")) }', N("", body="[Star]"))
add("Extension","custom mark (dictionary)", E('marks:(none,(size:5, draw: mark => cetz.draw.rect((-mark.size,-mark.size),(0,mark.size),fill:red)))'), E(''))
add("Extension","inherit and modify a mark", E('marks:(none,(inherit:"solid",size:14,fill:red))'), E('marks:(none,(inherit:"solid"))'))
add("Extension","register a mark name via set-style / marks dict", E('"-mine"', '') , E('"->"')) if False else None
add("Extension","fletcher.marks.test() debug helper", 'fletcher.marks.test((size:3, draw: mark => cetz.draw.circle((0,0),radius:mark.size)))', '[x]')

# ---- 6. mark shorthand syntax ----
arrows = ["->","<-","<->","=>","<=","<=>","==>","|->","|=>",">->","->>","<<->>",">>>-","hook->","hook'->","<-hook","-harpoon","harpoon'-","-harpoons","-|>","<|-|>","-}>","|-|","||-||","|||-","-o","O-*","@->","x-X","<>-<>","[]-[]","]-[","(-)","->-","-<-","|->-|","hook-/->>","-->","<..>","~>","-n","n!-n?","1-1!","1?-n"]
for s in arrows:
    esc = s.replace('\\','\\\\').replace('"','\\"')
    add("Arrow shorthand", f'"{s}"', E(f'"{esc}"'), E('"-"'))
for s in ["- -","--","---",". .","..","...","=","==","~"]:
    add("Line shorthand", f'"{s}"', E(f'"{s}"'), E('"-"'))
add("Line shorthand",'" " (no line, marks only)', E('"> >"'), E('">->"'))
for s in ["dashed","dotted","double","triple"]:
    add("Line shorthand", f'flag "{s}"', E(f'"->","{s}"'), E('"->"'))
for u in ["sym.arrow.r","sym.arrow.l.r","sym.arrow.double.r","sym.arrow.r.hook","sym.arrow.r.bar","sym.arrow.r.twohead","sym.arrow.r.tail"]:
    add("Symbol alias", u, E(u), E(''))

for dbg_bad,name in [('edge("->", colour: red)',"unknown edge() argument"),('node((0,0),[a], shape:"blob")',"unknown node shape"),('edge("-?>")',"unknown mark shorthand")]:
    add("Error reporting", name+" is rejected", 'diagram(node((0,0),[A]), '+dbg_bad+')')
    P[-1]['expect_error']=True
for p in P:
    if p['cat']=="Debug": p['margin']="30pt"
