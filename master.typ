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

// CE-1.0.0 (ADR-0015): optional colour-engine tokens via sys.inputs,
// same zero-injection pattern as layout_state.  Absent/empty tokens keep
// the frozen legacy literals below, so the default render is unchanged.
#let color-tokens = if "color_tokens" in sys.inputs and sys.inputs.color_tokens != "" {
  json(bytes(sys.inputs.color_tokens))
} else {
  (:)
}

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

#show: body => if page-preset == "mobile" {
  set page(
    width: 108mm,
    height: 192mm,
    margin: (top: 8mm, bottom: 8mm, left: 7mm, right: 7mm),
  )
  set text(size: 9.5pt)
  body
} else if page-preset == "a5" {
  set page(paper: "a5")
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
      if span.link != none and span.link != "" {
        link(span.link, styled)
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
  set text(lang: lang-code)
  set par(leading: 0.65em * lead-mult)

  if block.type == "heading" {
    heading(level: block.level, render-spans(block.spans))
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
    // Scale tall generated figures down so they can share a page instead of
    // leaving gaps. Imported images (page scans, photos) keep their size.
    let asset = context {
      let full = draw(width: (block.width_pt * w-scale) * 1pt)
      let max-height = max-figure-height * w-scale
      if inline-svg and measure(full).height > max-height { draw(height: max-height) } else { full }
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

  layout(avail => context {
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

#let idx = 0
#while idx < ordered-blocks.len() {
  let block = ordered-blocks.at(idx)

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

    if block.wrap_mode == "contour" and block.occupancy_grid != none and has-flow {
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
