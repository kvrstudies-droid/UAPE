// master.typ — Deterministic Zero-Injection Typst v0.15 Production Template
#import "@preview/mitex:0.2.8": mi, mitex
#import "@preview/meander:0.4.6"
#import "@preview/wrap-it:0.1.1": wrap-content

#let manifest = json(bytes(sys.inputs.ir_json))
#let layout-state = if "layout_state" in sys.inputs and sys.inputs.layout_state != "" {
  json(bytes(sys.inputs.layout_state))
} else {
  (overrides: (:), block_order: none)
}

#let overrides = if "overrides" in layout-state and layout-state.overrides != none {
  layout-state.overrides
} else {
  (:)
}

#let get-override(block-id, key, default-val) = {
  if block-id in overrides {
    let entry = overrides.at(block-id)
    if key in entry and entry.at(key) != none {
      entry.at(key)
    } else {
      default-val
    }
  } else {
    default-val
  }
}

// ADE-1.0.0 (ADR-0016): opt-in design-plan tokens via layout_state.
// Absent ade_plan => legacy defaults => byte-identical render (R-ADE-DEF-001).
#let has-ade = "ade_plan" in layout-state and layout-state.ade_plan != none
#let ade-plan = if has-ade { layout-state.ade_plan } else { (:) }
#let ade-tokens = if "ade_tokens" in layout-state and layout-state.ade_tokens != none {
  layout-state.ade_tokens
} else {
  (:)
}
#let get-ade-token(block-id, key, default-val) = {
  if block-id in ade-tokens {
    let entry = ade-tokens.at(block-id)
    if key in entry and entry.at(key) != none {
      entry.at(key)
    } else {
      default-val
    }
  } else {
    default-val
  }
}

// CE-1.0.0 (ADR-0015): optional colour-engine tokens via sys.inputs,
// same zero-injection pattern as layout_state.  Absent/empty tokens keep
// the frozen legacy literals below, so the default render is unchanged.
#let color-tokens = if "color_tokens" in sys.inputs and sys.inputs.color_tokens != "" {
  json(bytes(sys.inputs.color_tokens))
} else {
  (:)
}

#let mcq-mode = if "mcq_mode" in sys.inputs and sys.inputs.mcq_mode != "" {
  sys.inputs.mcq_mode
} else {
  "keyed"
}

#let hf-spec = if "header_footer" in sys.inputs and sys.inputs.header_footer != "" {
  json(bytes(sys.inputs.header_footer))
} else {
  none
}

#show heading: set block(sticky: true)

#let tok(key, fallback) = {
  if key in color-tokens and color-tokens.at(key) != none {
    rgb(color-tokens.at(key))
  } else {
    fallback
  }
}

// CE-1.0.0: body ink follows the optional ink token; absent tokens keep
// the Typst default black (probe-verified byte-identical default render).
#set text(fill: tok("ink", black))

// Opt-in TypographyProfile via sys.inputs.typography_profile.
// Absent/empty keeps default renders byte-identical.
#let typo-profile = if "typography_profile" in sys.inputs and sys.inputs.typography_profile != "" {
  json(bytes(sys.inputs.typography_profile))
} else {
  none
}

#let doc-title = if "doc_title" in sys.inputs and sys.inputs.doc_title != "" {
  sys.inputs.doc_title
} else if "doc_title" in manifest {
  manifest.doc_title
} else {
  "Production Document"
}

#let default-lang = if "default_lang" in manifest { manifest.default_lang } else { "en" }
#let default-region = if "region" in manifest { manifest.region } else { "US" }
#let page-preset = if "page_preset" in manifest and manifest.page_preset != none {
  manifest.page_preset
} else {
  "a4"
}

#set page(
  paper: "a4",
  // CE-1.0.0: page fill only when a paper token is supplied (probe-verified
  // byte-identical when absent: fill stays none).
  fill: if "paper" in color-tokens { rgb(color-tokens.at("paper")) } else { none },
  margin: (top: 2.5cm, bottom: 2.5cm, left: 2.8cm, right: 2.8cm),
  header: context {
    if counter(page).get().first() > 1 [
      #grid(
        columns: (1fr, 1fr),
        align(left)[#smallcaps(doc-title)],
        align(right)[#counter(page).display()],
      )
      #v(3pt)
      #line(length: 100%, stroke: 0.5pt + tok("line", luma(140)))
    ]
  },
)

// FA-1.0.0 R-FA-7.1 + ADR-0004: documents may opt into assured Telugu
// families (e.g. Tiro Telugu, role classical-te) via the schema-validated
// font_primary_te / font_sans_te front-matter fields, which flow into
// ir_json. The default path (both fields unset) yields the exact
// pre-ADR-0004 tuple, so existing documents render byte-identically.
// Any family named here that is outside the assured inventory fails the
// render at the Typst unknown-family preflight (FA-SYS-001 fail-closed).
#let te-fonts = {
  let extra = ()
  if "font_primary_te" in manifest and manifest.font_primary_te != none {
    extra.push(manifest.font_primary_te)
  }
  if "font_sans_te" in manifest and manifest.font_sans_te != none {
    extra.push(manifest.font_sans_te)
  }
  if extra.len() == 0 {
    ("Libertinus Serif", "Noto Sans Telugu")
  } else {
    ("Libertinus Serif",) + extra + ("Noto Sans Telugu",)
  }
}
#set text(
  // FA-1.0.0 R-FA-7.1: explicit ordered fallback (fonts/manifest.json).
  // Latin/math/mono resolve from Typst's embedded families; Telugu from the
  // vendored set. System fonts are excluded at compile time.
  font: te-fonts,
  lang: default-lang,
  region: default-region,
  costs: (hyphenation: 100%, widow: 100%, orphan: 100%, runt: 100%),
)

#set par(
  justify: true,
  leading: 0.65em,
  linebreaks: "optimized",
)

#let render-hf-tokens(raw-str) = {
  let parts-t = raw-str.split("{{title}}")
  for (i-t, seg-t) in parts-t.enumerate() {
    if i-t > 0 { [#doc-title] }
    let parts-p = seg-t.split("{{page}}")
    for (i-p, seg-p) in parts-p.enumerate() {
      if i-p > 0 { [#counter(page).display()] }
      let parts-tot = seg-p.split("{{total_pages}}")
      for (i-tot, seg-tot) in parts-tot.enumerate() {
        if i-tot > 0 { [#counter(page).final().first()] }
        [#seg-tot]
      }
    }
  }
}

#let render-hf-slot(slot, font-sz, link-fill, text-fill) = {
  let lbl = slot.at("label", default: "")
  if lbl == "" { return [] }
  let url = slot.at("url", default: none)
  let body = render-hf-tokens(lbl)
  if url != none and url != "" {
    link(url)[#text(size: font-sz, fill: link-fill)[#body]]
  } else {
    text(size: font-sz, fill: text-fill)[#body]
  }
}

#let render-hf-band(band, is-footer: false) = {
  layout(avail => {
    let narrow = avail.width.pt() < 320
    let fsz = if narrow { 7.5pt } else { 8pt }
    let l-fill = tok("accent", rgb("#0B57D0"))
    let t-fill = tok("muted", luma(100))
    let rule = line(length: 100%, stroke: 0.4pt + tok("line", luma(180)))
    let row = if narrow {
      grid(
        columns: (1fr, auto),
        column-gutter: 6pt,
        align(left)[#render-hf-slot(band.left, fsz, l-fill, t-fill)],
        align(right)[#render-hf-slot(band.right, fsz, l-fill, t-fill)],
      )
    } else {
      grid(
        columns: (1fr, 1fr, 1fr),
        column-gutter: 8pt,
        align(left)[#render-hf-slot(band.left, fsz, l-fill, t-fill)],
        align(center)[#render-hf-slot(band.middle, fsz, l-fill, t-fill)],
        align(right)[#render-hf-slot(band.right, fsz, l-fill, t-fill)],
      )
    }
    if is-footer {
      [#rule #v(2pt) #row]
    } else {
      [#row #v(2pt) #rule]
    }
  })
}

#show: body => if has-ade or page-preset == "mobile" or hf-spec != none {
  let custom-hdr = if hf-spec != none {
    if not hf-spec.header.enabled { none }
    else if hf-spec.header.has_content { context render-hf-band(hf-spec.header, is-footer: false) }
    else { auto }
  } else { auto }
  let custom-ftr = if hf-spec != none {
    if not hf-spec.footer.enabled { none }
    else if hf-spec.footer.has_content { context render-hf-band(hf-spec.footer, is-footer: true) }
    else if has-ade or page-preset == "mobile" {
      context [
        #line(length: 100%, stroke: 0.4pt + tok("line", luma(180)))
        #v(2pt)
        #grid(
          columns: (1fr, 1fr),
          align(left)[#text(size: 8.5pt, fill: tok("muted", luma(110)))[#doc-title]],
          align(right)[#text(size: 8.5pt, fill: tok("muted", luma(110)))[Page #counter(page).display() of #counter(page).final().first()]],
        )
      ]
    } else { auto }
  } else {
    context [
      #line(length: 100%, stroke: 0.4pt + tok("line", luma(180)))
      #v(2pt)
      #grid(
        columns: (1fr, 1fr),
        align(left)[#text(size: 8.5pt, fill: tok("muted", luma(110)))[#doc-title]],
        align(right)[#text(size: 8.5pt, fill: tok("muted", luma(110)))[Page #counter(page).display() of #counter(page).final().first()]],
      )
    ]
  }
  set page(
    header-ascent: 20%,
    footer-descent: 20%,
    ..if custom-hdr != auto { (header: custom-hdr) } else { (:) },
    ..if custom-ftr != auto { (footer: custom-ftr) } else { (:) },
  )
  set text(
    top-edge: "ascender",
    bottom-edge: "descender",
    costs: (hyphenation: 50%, widow: 100%, orphan: 100%, runt: 50%),
  )
  set par(
    leading: 0.85em,
    spacing: 1.35em,
    justification-limits: (
      spacing: (min: 75% + 0pt, max: 135% + 0pt),
      tracking: (min: 0pt, max: 0pt),
    ),
  )
  set list(spacing: 0.9em)
  set enum(spacing: 0.9em)
  body
} else {
  body
}

#show: body => if page-preset == "mobile" {
  set page(
    width: 108mm,
    height: 192mm,
    margin: (top: 15mm, bottom: 14mm, left: 7mm, right: 7mm),
    header-ascent: 20%,
    footer-descent: 20%,
  )
  set text(size: 9.5pt)
  set par(justify: false)
  body
} else if page-preset == "a5" {
  if has-ade {
    set page(paper: "a5", margin: (top: 16mm, bottom: 16mm, left: 16mm, right: 16mm))
    set text(size: 10pt)
    body
  } else {
    set page(paper: "a5")
    body
  }
} else if page-preset == "a6" {
  set page(paper: "a6", margin: (top: 14mm, bottom: 14mm, left: 9mm, right: 9mm))
  set text(size: 9.5pt)
  body
} else if page-preset == "letter" {
  set page(paper: "us-letter")
  body
} else if page-preset == "legal" {
  set page(paper: "us-legal")
  body
} else {
  body
}

#show: body => if typo-profile != none {
  set text(
    top-edge: typo-profile.top_edge,
    bottom-edge: typo-profile.bottom_edge,
    hyphenate: typo-profile.hyphenate,
  )
  set par(
    leading: typo-profile.leading_em * 1em,
    spacing: typo-profile.spacing_em * 1em,
    justify: typo-profile.justify,
    first-line-indent: typo-profile.first_line_indent_em * 1em,
    hanging-indent: typo-profile.hanging_indent_em * 1em,
    justification-limits: (
      spacing: (min: 66.67% + 0pt, max: 150% + 0pt),
      tracking: (min: typo-profile.tracking_min_em * 1em, max: typo-profile.tracking_max_em * 1em),
    ),
  )
  show table: it => if typo-profile.tabular_tables {
    set text(number-width: "tabular")
    it
  } else {
    it
  }
  show emph: it => if typo-profile.telugu_emph_mode == "bold" {
    strong(it.body)
  } else if typo-profile.telugu_emph_mode == "accent" {
    text(fill: tok("accent", rgb("#0B57D0")))[#it.body]
  } else {
    it
  }
  if typo-profile.align == "center" {
    set align(center)
    body
  } else if typo-profile.align == "right" {
    set align(right)
    body
  } else {
    body
  }
} else {
  body
}

#let render-spans(spans) = {
  for span in spans {
    if span.kind == "math" {
      if span.display {
        mitex(span.latex)
      } else {
        mi(span.latex)
      }
    } else {
      let body = if span.code { raw(span.text) } else { [#span.text] }
      let styled = if span.bold and span.italic {
        strong(emph(body))
      } else if span.bold {
        strong(body)
      } else if span.italic {
        emph(body)
      } else {
        body
      }
      let styled = if "underline" in span and span.underline {
        underline(evade: true, styled)
      } else {
        styled
      }
      let styled = if "sub" in span and span.sub {
        sub(styled)
      } else {
        styled
      }
      let styled = if "super" in span and span.super {
        super(styled)
      } else {
        styled
      }
      if span.link != none and span.link != "" {
        if has-ade {
          link(span.link, text(fill: tok("accent", rgb("#0B57D0")))[#underline(styled)])
        } else {
          link(span.link, styled)
        }
      } else {
        styled
      }
    }
  }
}

#let max-figure-height = 250pt

#let render-simple-block(block) = {
  let lang-code = if "lang" in block and block.lang != none { block.lang } else { default-lang }
  let lead-mult = float(get-override(block.id, "leading_mult", 1.0))
  let base-leading = if typo-profile != none {
    typo-profile.leading_em * 1em
  } else if has-ade or page-preset == "mobile" {
    0.85em
  } else {
    0.65em
  }
  set text(lang: lang-code)
  set par(leading: base-leading * lead-mult)

  if block.type == "heading" {
    if has-ade and block.id in ade-tokens {
      let gb = float(get-ade-token(block.id, "gap_before_pt", 0.0))
      let fs = float(get-ade-token(block.id, "font_size_pt", 11.0))
      if gb > 0.0 {
        v(gb * 1pt, weak: true)
      }
      heading(level: block.level, text(size: fs * 1pt)[#render-spans(block.spans)])
    } else {
      heading(level: block.level, render-spans(block.spans))
    }
  } else if block.type == "paragraph" {
    context {
      let pos = here().position()
      [#metadata((id: block.id, edge: "start", page: pos.page, x: pos.x.pt(), y: pos.y.pt())) <p_bound>]
    }
    render-spans(block.spans)
    parbreak()
    context {
      let pos = here().position()
      [#metadata((id: block.id, edge: "end", page: pos.page, x: pos.x.pt(), y: pos.y.pt())) <p_bound>]
    }
  } else if block.type == "list" {
    if block.ordered {
      enum(..block.items.map(item => render-spans(item)))
    } else {
      list(..block.items.map(item => render-spans(item)))
    }
  } else if block.type == "table" {
    table(
      columns: block.column_widths.map(w => w * 1fr),
      table.header(
        ..block.headers.map(h => table.cell(
          colspan: h.colspan,
          rowspan: h.rowspan,
          strong(render-spans(h.spans)),
        ))
      ),
      ..for row in block.rows {
        row.map(c => table.cell(
          colspan: c.colspan,
          rowspan: c.rowspan,
          render-spans(c.spans),
        ))
      },
    )
  } else if block.type == "image" {
    let w-scale = float(get-override(block.id, "width_scale", 1.0))
    let inline-prefix = "data:image/svg+xml,"
    let inline-svg = block.asset_rel_path.starts-with(inline-prefix)
    let draw(..size) = if inline-svg {
      image(
        bytes(block.asset_rel_path.slice(inline-prefix.len())),
        format: "svg",
        alt: block.alt_text,
        ..size,
      )
    } else {
      image(block.asset_rel_path, alt: block.alt_text, ..size)
    }
    // Scale wide or tall generated figures down so they fit the remaining
    // available space (critical on mobile 108mm and ADE digital/print layouts)
    // while keeping the pre-LCC default A4 path byte-identical.
    let asset = if has-ade or page-preset == "mobile" {
      layout(avail => context {
        let max-expand = if page-preset == "mobile" { 6mm } else { 15mm }
        let natural-w = (block.width_pt * w-scale) * 1pt
        let expand-w = if natural-w > avail.width {
          calc.min(natural-w - avail.width, max-expand)
        } else {
          0pt
        }
        let target-w = calc.min(natural-w, avail.width + expand-w)
        let full = draw(width: target-w)
        let max-h = calc.min(max-figure-height * w-scale, avail.height * 0.90)
        let fitted = if measure(full).height > max-h {
          draw(height: max-h)
        } else {
          full
        }
        if expand-w > 0pt {
          pad(x: -expand-w / 2)[#align(center)[#fitted]]
        } else {
          fitted
        }
      })
    } else {
      context {
        let full = draw(width: (block.width_pt * w-scale) * 1pt)
        let max-height = max-figure-height * w-scale
        if inline-svg and measure(full).height > max-height { draw(height: max-height) } else { full }
      }
    }
    if inline-svg {
      // Declarative fences already carry the manuscript's numbered caption.
      figure(asset, caption: if block.caption != none [#block.caption], supplement: none, numbering: none)
    } else {
      figure(asset, caption: if block.caption != none [#block.caption])
    }
  } else if block.type == "diagnostic" {
    if not ("reader_visible" in block) or block.reader_visible {
      let message = if "reader_message" in block and block.reader_message != none {
        block.reader_message
      } else {
        "Figure unavailable. The remaining content is retained."
      }
      std.block(
        width: 100%,
        inset: 10pt,
        radius: 3pt,
        fill: tok("danger_tint", rgb("#FFF4F4")),
        stroke: (left: 3pt + tok("danger", rgb("#C62828"))),
        [#message],
      )
    }
  } else if block.type == "title" {
    let fs = float(get-ade-token(block.id, "font_size_pt", 20.0))
    std.block(width: 100%, below: 12pt)[
      #text(size: fs * 1pt, weight: "bold")[#render-spans(block.spans)]
    ]
  } else if block.type == "code_block" {
    let fs = float(get-ade-token(block.id, "font_size_pt", 9.25))
    let lines = block.code.split("\n").len()
    std.block(
      width: 100%,
      inset: 8pt,
      radius: 3pt,
      fill: tok("surface_muted", rgb("#F3F4F6")),
      stroke: 0.5pt + tok("line", luma(200)),
      breakable: lines > 12,
    )[
      #set text(size: fs * 1pt)
      #raw(block.code, block: true)
    ]
  } else if block.type == "math_block" {
    align(center)[#mitex(block.latex)]
  } else if block.type == "source_attribution" {
    let fs = float(get-ade-token(block.id, "font_size_pt", 9.0))
    text(size: fs * 1pt, fill: tok("muted", luma(90)))[#emph(render-spans(block.spans))]
  } else if block.type == "callout" {
    let is-warn = block.kind == "warning"
    let border-c = if is-warn { tok("danger", rgb("#C62828")) } else { tok("accent", rgb("#0B57D0")) }
    let fill-c = if is-warn { tok("danger_tint", rgb("#FFF4F4")) } else { tok("surface_muted", rgb("#F3F4F6")) }
    let lead = if block.title != "" { block.title } else { block.kind }
    std.block(
      width: 100%,
      inset: 9pt,
      radius: 3pt,
      fill: fill-c,
      stroke: (left: 3pt + border-c),
      breakable: false,
    )[
      #strong[#lead:] #render-spans(block.spans)
    ]
  } else if block.type == "mcq" {
    let usable-h = if has-ade and "geometry" in ade-plan { float(ade-plan.geometry.usable_h_pt) } else { 700.0 }
    let budget-h = 0.65 * usable-h * 1pt
    let spec = if "spec" in block and block.spec != none { block.spec } else { (:) }
    let typology = if "typology" in block and block.typology != none { block.typology } else { none }
    let opt-items = block.options.map(opt => [#strong[#opt.label)] #render-spans(opt.content)])
    let core = [
      #if "stimulus" in spec and spec.stimulus != none {
        std.block(
          width: 100%,
          inset: (left: 8pt, y: 6pt, right: 8pt),
          stroke: (left: 2pt + tok("accent", rgb("#0B57D0"))),
          fill: tok("tint", rgb("#F8FAFC")),
        )[
          #text(size: 8.5pt, weight: "bold", fill: tok("accent", rgb("#0B57D0")))[#upper(spec.stimulus.at("mode", default: "Stimulus"))]
          #linebreak()
          #if "spans" in spec.stimulus { render-spans(spec.stimulus.spans) } else { spec.stimulus.at("body", default: "") }
        ]
        v(4pt, weak: true)
      }
      #strong[\[#block.question_number.\]] #if typology != none and "display_label" in spec {
        text(size: 8pt, fill: tok("muted", rgb("#475569")))[\[#{spec.display_label}#if "select_n" in spec { " · Select " + str(spec.select_n) }\] ]
      }#render-spans(block.stem)
      #if "stem_blocks" in spec and spec.stem_blocks.len() > 0 {
        for sb in spec.stem_blocks {
          v(3pt, weak: true)
          if sb.type == "paragraph" {
            render-spans(sb.spans)
          } else if sb.type == "list" {
            pad(left: 10pt)[
              #for (idx-l, it-l) in sb.items.enumerate() [
                #if sb.at("ordered", default: false) [#strong[#(idx-l + 1).] ] else [• ]
                #render-spans(it-l)
                #v(2pt, weak: true)
              ]
            ]
          } else if sb.type == "table" {
            let hdrs = sb.at("headers", default: ())
            let rows = sb.at("rows", default: ())
            let ncols = if hdrs.len() > 0 { hdrs.len() } else if rows.len() > 0 { rows.at(0).len() } else { 1 }
            layout(avail => {
              let narrow = avail.width.pt() < 320
              let t-cols = if narrow and ncols >= 3 { (1fr,) * ncols } else { (auto,) * ncols }
              set text(size: if narrow { 0.9em } else { 1em })
              table(
                columns: t-cols,
                stroke: 0.5pt + tok("line", rgb("#CBD5E1")),
                inset: if narrow { 3.5pt } else { 5pt },
                ..if hdrs.len() > 0 { (table.header(..hdrs.map(h => strong[#h])),) } else { () },
                ..rows.flatten().map(c => [#c])
              )
            })
          } else if sb.type == "image" {
            layout(avail => {
              let img-w = calc.min(float(sb.at("width_pt", default: 320.0)) * 1pt, avail.width)
              figure(
                image(sb.asset_rel_path, width: img-w),
                caption: if sb.at("caption", default: none) != none [#sb.caption],
              )
            })
          }
        }
      }
      #if "statements" in spec and spec.statements.len() > 0 {
        v(0.35em, weak: true)
        pad(left: 0.7em)[
          #for st in spec.statements [
            #strong[#st.label:] #if "spans" in st { render-spans(st.spans) } else { st.text }
            #v(0.18em, weak: true)
          ]
        ]
      }
      #if "left_items" in spec and "right_items" in spec {
        v(0.35em, weak: true)
        let hdrs = spec.at("matrix_headers", default: ("List I", "List II"))
        layout(avail => {
          let narrow = avail.width.pt() < 320
          set text(size: if narrow { 0.9em } else { 1em })
          table(
            columns: (1fr, 1fr),
            stroke: 0.5pt + tok("line", rgb("#CBD5E1")),
            inset: if narrow { 3.5pt } else { 5pt },
            table.header([#strong[#hdrs.at(0, default: "List I")]], [#strong[#hdrs.at(1, default: "List II")]]),
            ..range(calc.max(spec.left_items.len(), spec.right_items.len())).map(k => (
              [#spec.left_items.at(k, default: "")],
              [#spec.right_items.at(k, default: "")],
            )).flatten()
          )
        })
      }
      #if "matrix_rows" in spec and spec.matrix_rows.len() > 0 {
        v(0.35em, weak: true)
        let hdrs = spec.at("matrix_headers", default: ())
        let ncols = if hdrs.len() > 0 { hdrs.len() } else { spec.matrix_rows.at(0).len() }
        layout(avail => {
          let narrow = avail.width.pt() < 320
          let t-cols = if narrow and ncols >= 3 { (1fr,) * ncols } else { (auto,) * ncols }
          set text(size: if narrow { 0.9em } else { 1em })
          table(
            columns: t-cols,
            stroke: 0.5pt + tok("line", rgb("#CBD5E1")),
            inset: if narrow { 3.5pt } else { 5pt },
            ..if hdrs.len() > 0 { (table.header(..hdrs.map(h => strong[#h])),) } else { () },
            ..spec.matrix_rows.flatten().map(c => [#c])
          )
        })
      }
      #if "sequence_items" in spec and spec.sequence_items.len() > 0 {
        v(0.35em, weak: true)
        pad(left: 0.7em)[
          #for (idx-s, it-s) in spec.sequence_items.enumerate() [
            #strong[#(idx-s + 1)).] #it-s #h(0.7em)
          ]
        ]
      }
      #if "word_bank" in spec and spec.word_bank.len() > 0 {
        v(0.35em, weak: true)
        std.block(inset: 0.5em, stroke: 0.5pt + tok("line", rgb("#CBD5E1")), radius: 3pt)[
          #strong[Word Bank:] #spec.word_bank.join("  |  ")
        ]
      }
      #if "bowtie" in spec and spec.bowtie != none {
        v(0.35em, weak: true)
        let bt = spec.bowtie
        layout(avail => {
          let narrow = avail.width.pt() < 320
          if narrow {
            table(
              columns: (1fr,),
              stroke: 0.5pt + tok("line", rgb("#CBD5E1")),
              inset: 4pt,
              [#strong[Actions to Take] \ #for a in bt.at("actions", default: ()) [- #a \ ]],
              [#strong[Condition] \ #for c in bt.at("condition", default: ()) [- #c \ ]],
              [#strong[Parameters to Monitor] \ #for p in bt.at("parameters", default: ()) [- #p \ ]],
            )
          } else {
            table(
              columns: (1fr, 1fr, 1fr),
              stroke: 0.5pt + tok("line", rgb("#CBD5E1")),
              inset: 6pt,
              table.header([#strong[Actions to Take]], [#strong[Condition]], [#strong[Parameters to Monitor]]),
              [#for a in bt.at("actions", default: ()) [- #a \ ]],
              [#for c in bt.at("condition", default: ()) [- #c \ ]],
              [#for p in bt.at("parameters", default: ()) [- #p \ ]],
            )
          }
        })
      }
      #if opt-items.len() > 0 {
        v(0.35em, weak: true)
        layout(avail => context {
          let max-w = calc.max(..opt-items.map(it => measure(it).width.pt()))
          let cols = if avail.width.pt() >= 320 and max-w <= avail.width.pt() * 0.21 and opt-items.len() >= 4 {
            (1fr, 1fr, 1fr, 1fr)
          } else if max-w <= avail.width.pt() * 0.44 and opt-items.len() >= 2 {
            (1fr, 1fr)
          } else {
            (1fr,)
          }
          grid(columns: cols, column-gutter: 0.7em, row-gutter: 0.35em, ..opt-items)
        })
      }
      #if mcq-mode == "keyed" and block.answers.len() > 0 {
        v(4pt, weak: true)
        text(weight: "bold", fill: tok("accent", rgb("#0B57D0")))[Ans: #block.answers.join(", ")]
      }
    ]
    layout(avail => context {
      let core-h = measure(width: avail.width, core).height
      std.block(width: 100%, breakable: core-h > budget-h)[#core]
    })
    if mcq-mode == "keyed" and block.explanation.len() > 0 {
      v(4pt, weak: true)
      pad(left: 10pt)[
        #for exp-para in block.explanation {
          render-spans(exp-para)
          parbreak()
        }
      ]
    }
  } else if block.type == "promotion" {
    let is-digital = has-ade and "media_target" in ade-plan and ade-plan.media_target == "digital"
    if is-digital {
      let g-fill = gradient.linear(
        tok("grad_start", rgb("#0F172A")),
        tok("grad_end", rgb("#1E293B")),
        angle: 135deg,
      )
      std.block(
        width: 100%,
        inset: 12pt,
        radius: 6pt,
        fill: g-fill,
        breakable: false,
      )[
        #set text(fill: tok("ink", rgb("#F8FAFC")))
        #strong[#block.heading]
        #v(6pt, weak: true)
        #for item in block.links {
          box(
            inset: (x: 8pt, y: 4pt),
            radius: 4pt,
            stroke: 0.5pt + tok("accent", rgb("#38BDF8")),
          )[#render-spans(item) →]
          h(6pt)
        }
      ]
    } else {
      std.block(
        width: 100%,
        inset: 10pt,
        radius: 3pt,
        fill: tok("surface_muted", rgb("#F8FAFC")),
        stroke: 0.75pt + tok("line", luma(140)),
        breakable: false,
      )[
        #strong[#block.heading]
        #v(4pt, weak: true)
        #list(..block.links.map(item => render-spans(item)))
      ]
    }
  }
}

#let emit-probed-block(block, rendered) = {
  let eff-align = get-override(block.id, "align", if "align" in block { block.align } else { "none" })
  let eff-wrap = if "wrap_mode" in block { block.wrap_mode } else { "none" }
  let gap-after = float(get-override(block.id, "gap_after_pt", 10.0))
  let break-before = get-override(block.id, "page_break_before", false)

  if break-before {
    pagebreak(weak: true)
  }

  let inner = layout(avail => context {
    let pos = here().position()
    let m = measure(width: avail.width, rendered)
    let caption-height = if "caption" in block and block.caption != none {
      measure(width: avail.width, text(size: 0.85em)[#block.caption]).height.pt() + 7.0
    } else { 0.0 }
    [
      #metadata((
        id: block.id,
        kind: block.type,
        page: pos.page,
        x: pos.x.pt(),
        y: pos.y.pt(),
        width_pt: m.width.pt(),
        height_pt: m.height.pt(),
        available_width_pt: avail.width.pt(),
        caption_height_pt: caption-height,
        align: eff-align,
        wrap_mode: eff-wrap,
      )) <probe>
      #rendered
    ]
  })
  if has-ade and block.type == "heading" {
    std.block(sticky: true, breakable: false)[#inner]
  } else {
    inner
  }
  v(gap-after * 1pt, weak: true)
}

// Reorder blocks if Stage 5 supplied a backfill sequence in layout_state.block_order
#let raw-blocks = manifest.blocks
#let ordered-blocks = if "block_order" in layout-state and layout-state.block_order != none {
  let by-id = (:)
  for b in raw-blocks {
    by-id.insert(b.id, b)
  }
  layout-state.block_order.filter(bid => bid in by-id).map(bid => by-id.at(bid))
} else {
  raw-blocks
}

#let span-plain-text(spans) = {
  spans.map(sp => {
    if "text" in sp { sp.text } else if "latex" in sp { sp.latex } else { "" }
  }).join("")
}

#let render-answer-key(mcqs, title-text: "Answer Key") = {
  if mcqs.len() > 0 {
    v(0.8em, weak: true)
    std.block(
      width: 100%,
      inset: 0.7em,
      stroke: 0.5pt + tok("line", rgb("#CBD5E1")),
      fill: tok("tint", rgb("#F8FAFC")),
      radius: 4pt,
    )[
      #strong[#title-text]
      #v(0.35em, weak: true)
      #for b in mcqs [
        #strong[\[#b.question_number.\]] #b.answers.join(", ")
        #if b.explanation.len() > 0 [
          — #for exp-para in b.explanation { render-spans(exp-para); [ ] }
        ]
        #v(0.25em, weak: true)
      ]
    ]
    v(0.8em, weak: true)
  }
}

#let article-mcqs = ()
#let idx = 0
#while idx < ordered-blocks.len() {
  let block = ordered-blocks.at(idx)

  if mcq-mode == "article_key" and block.type == "heading" and int(block.level) == 1 and article-mcqs.len() > 0 {
    render-answer-key(article-mcqs, title-text: "Answer Key")
    article-mcqs = ()
  }
  if mcq-mode == "article_key" and block.type == "mcq" and block.answers.len() > 0 {
    article-mcqs.push(block)
  }

  if block.type == "diagnostic" and "reader_visible" in block and not block.reader_visible {
    idx += 1
    continue
  }

  if block.type == "stem_plot" {
    let eff-align = get-override(block.id, "align", block.align)
    let w-scale = float(get-override(block.id, "width_scale", 1.0))
    let pad-w = (if block.padded_width_pt != none { block.padded_width_pt } else { block.width_pt }) * w-scale
    let pad-h = (if block.padded_height_pt != none { block.padded_height_pt } else { block.width_pt * 0.75 }) * w-scale
    let pad-pt = block.padding_pt * w-scale

    let fig-box = box(
      width: pad-w * 1pt,
      height: pad-h * 1pt,
      inset: pad-pt * 1pt,
      image(block.svg_rel_path, width: 100%, height: 100%, alt: block.alt_text),
    )

    // Contour flow needs text to wrap. Without a following paragraph or list
    // meander fills the rest of the page and can emit a blank one.
    let has-flow = (
      idx + 1 < ordered-blocks.len()
      and ordered-blocks.at(idx + 1).type in ("paragraph", "list")
    )
    let ade-contour-ok = if has-ade and "geometry" in ade-plan {
      (float(ade-plan.geometry.usable_w_pt) - pad-w) >= 110.0
    } else {
      true
    }

    if block.wrap_mode == "contour" and block.occupancy_grid != none and has-flow and ade-contour-ok {
      let flow-blocks = ()
      let lookahead = idx + 1
      while (
        lookahead < ordered-blocks.len()
        and flow-blocks.len() < 3
        and ordered-blocks.at(lookahead).type in ("paragraph", "list")
      ) {
        flow-blocks.push(ordered-blocks.at(lookahead))
        lookahead += 1
      }

      let grid-data = block.occupancy_grid
      let n = grid-data.len()
      let side = if eff-align == "left" { top + left } else { top + right }
      let custom-h = get-override(block.id, "meander_box_height_pt", none)

      let contour-flow = [
        #meander.reflow({
          import meander: *
          opt.placement.spacing(below: 0.65em)
          placed(
            side,
            boundary: contour.grid(
              div: n,
              (x, y) => {
                let row = calc.min(n - 1, calc.max(0, int(y * n)))
                let col = calc.min(n - 1, calc.max(0, int(x * n)))
                grid-data.at(row).at(col)
              },
            ),
            fig-box,
          )
          if custom-h != none {
            container(width: 100%, height: float(custom-h) * 1pt)
          } else {
            container(width: 100%)
          }
          content[
            #for fb in flow-blocks {
              render-simple-block(fb)
            }
          ]
          opt.overflow.custom(data => {
            parbreak()
            data.styled
          })
        })
        #if block.caption != none {
          align(center)[#emph(block.caption)]
        }
      ]
      emit-probed-block(block, contour-flow)
      idx = lookahead
    } else if (
      block.wrap_mode == "rectangular"
      and idx + 1 < ordered-blocks.len()
      and ordered-blocks.at(idx + 1).type == "paragraph"
    ) {
      let side = if eff-align == "left" { left } else { right }
      let rect-flow = wrap-content(
        figure(fig-box, caption: if block.caption != none [#block.caption]),
        render-simple-block(ordered-blocks.at(idx + 1)),
        align: side,
        column-gutter: 1em,
      )
      emit-probed-block(block, rect-flow)
      idx += 2
    } else {
      let standalone-fig = figure(
        fig-box,
        caption: if block.caption != none [#block.caption],
      )
      emit-probed-block(block, standalone-fig)
      idx += 1
    }
  } else {
    emit-probed-block(block, render-simple-block(block))
    idx += 1
  }
}

#if mcq-mode == "article_key" and article-mcqs.len() > 0 {
  render-answer-key(article-mcqs, title-text: "Answer Key")
}

#if mcq-mode == "end_key" {
  let groups = ()
  let cur-title = none
  let cur-mcqs = ()
  for b in ordered-blocks {
    if b.type == "heading" and int(b.level) <= 2 {
      if cur-mcqs.len() > 0 {
        groups.push((title: cur-title, mcqs: cur-mcqs))
        cur-mcqs = ()
      }
      cur-title = span-plain-text(b.spans)
    } else if b.type == "mcq" and b.answers.len() > 0 {
      cur-mcqs.push(b)
    }
  }
  if cur-mcqs.len() > 0 {
    groups.push((title: cur-title, mcqs: cur-mcqs))
  }
  if groups.len() > 0 {
    pagebreak(weak: true)
    [== Answer Key]
    v(0.4em, weak: true)
    let multi-group = groups.len() > 1
    for grp in groups [
      #if multi-group and grp.title != none [
        #v(0.35em, weak: true)
        #strong[#grp.title]
        #v(0.2em, weak: true)
      ]
      #for b in grp.mcqs [
        #strong[\[#b.question_number.\]] #b.answers.join(", ")
        #if b.explanation.len() > 0 [
          — #for exp-para in b.explanation { render-spans(exp-para); [ ] }
        ]
        #v(0.25em, weak: true)
      ]
    ]
  }
}
