# PyCairo — local native build artifact record (this sandbox, 2026-12-18)

Classification (brief item 7): pycairo in this environment is a **local native build
artifact**, not a fetched platform wheel (PyPI pycairo 1.29.2 publishes Windows wheels
only; Linux installs build from source). A source rebuild is **not** the same artifact as
the archived wheel — version match (1.29.2) does not establish byte identity.

## 1. Wheel identities (all distinct bytes — non-reproducibility limitation)

| Wheel | sha256 | Provenance |
|---|---|---|
| **Archived (pre-Continue, transfer candidate)** | `0a45bf921d620858aa1155a589e5a967263a316899d8934f3759a42791daadda` (130,876 B) | built in the earlier builder sandbox from source; installed there via `direct_url.json` |
| Pre-Continue pip-cache rebuild of same source | `da645b24…` (recorded prefix only; full value not retained) | pip build cache copy — **differs from archived wheel** → builds were already non-bit-reproducible before this session |
| **This session, local-directory build** (installed in `.venv`) | `b49436498f08bf77e729514ca1286d2a8402307aa5e60452e61638c38990b992` (130,897 B) | `pip wheel --no-build-isolation` of `pygobject/pycairo` tag v1.29.2 checkout; path `.cache/native-build/wheels/` |
| This session, index-sdist identity build (pip cache slot) | `bf0880755201019da6deb20397cd60d94b423f654637e39c5d2d5e51bb831036` | `pip wheel --no-build-isolation pycairo==1.29.2` (PyPI sdist) into slot `~/.cache/pip/wheels/cd/75/2a/b136fa81ce1940705d0b85aac986aba38c3db56ee9ee13b2b0/` — same slot the pre-Continue environment used |

**Limitation (recorded):** four builds of "pycairo 1.29.2" produced at least three
different byte streams. Wheel hashes are per-artifact facts; they are not evidence of
reproducible builds (forbidden equivalence). Any transfer/verification must pin one exact
hash and treat the others as different artifacts.

## 2. Build source and inputs

- Source: `github.com/pygobject/pycairo` tag **v1.29.2**, commit
  `5617d48b204e817779c259d958470527f034cb96` (verified `git describe` = v1.29.2).
- Build backend: meson-python (manifest pins meson 1.12.1, ninja 1.13.2,
  meson-python 0.22.1), `--no-build-isolation`.
- Python headers: cpython v3.11.2 tarball, sha256
  `5ce2b6e8363d3a170e6fc2c5b7ef26f2c2565d4c4183ff092d3d36b7727499e8` (byte-identical to
  the pre-Continue source archive), `./configure` only (`pyconfig.h`, `Include/Python.h`).
- CFLAGS `-I<cpython> -I<cpython>/Include`; LDFLAGS `-Wl,-rpath,<prefix>/lib
  -Wl,-rpath,<prefix>/lib/x86_64-linux-gnu`.

## 3. Native-library prefix

`/home/REDACTED/UAPE/.cache/rendering-deps-prefix` (rebuilt this session — the archived
`/home/REDACTED/UAPE/.cache/rendering-deps/prefix` did not survive the sandbox reset).

Built native inputs (sha256):

| Library | sha256 | Source pin (see `logs/native-build-pins.txt`) |
|---|---|---|
| `lib/libz.so.1.3.1` | `bc19eb69a6c27e3c1f8cdbbaf5d006e407f5953f5520c81c09bff548a0781eb4` | zlib v1.3.1 `51b7f2a…` |
| `lib/libpng16.so.1.6.59.0` | `c5833d169e848aa769553cc10bbeb83c43dab9f1d84d5579714896ffe5a7c085` | libpng v1.6.59 `cd952f4…` |
| `lib/x86_64-linux-gnu/libpixman-1.so.0.44.2` | `a71ad817a4c8d87f4579f84d7ab57e87776b675e996b0ea9d1116ba7a1625973` | pixman-0.44.2 `46655e1…` |
| `lib/x86_64-linux-gnu/libcairo.so.2.11804.4` | `ef6e67ba475d84cad85685639fe309f261343a7ffa8de5525bbbc463d1973ba8` | cairo 1.18.4 `4541e0c…` |

(Source archives: cpython tarball above; other sources are git checkouts pinned by commit
in `logs/native-build-pins.txt`.)

## 4. ELF data (this session's installed extension)

File: `.venv/lib/python3.11/site-packages/cairo/_cairo.cpython-311-x86_64-linux-gnu.so`

- NEEDED: `libcairo.so.2`, `libc.so.6`
- RUNPATH: `/home/REDACTED/UAPE/.cache/rendering-deps-prefix/lib:/home/REDACTED/UAPE/.cache/rendering-deps-prefix/lib/x86_64-linux-gnu`

`libcairo.so.2.11804.4`:

- NEEDED: `libm.so.6`, `libz.so.1`, `libpng16.so.16`, `libpixman-1.so.0`, `libc.so.6`
- RUNPATH: same prefix directories (added via LDFLAGS at cairo link — matches the
  archived design where each load level carries its own path)

## 5. ldd resolution (this session)

```
_cairo.cpython-311-x86_64-linux-gnu.so
  libcairo.so.2 => /home/REDACTED/UAPE/.cache/rendering-deps-prefix/lib/x86_64-linux-gnu/libcairo.so.2
  libz.so.1     => /home/REDACTED/UAPE/.cache/rendering-deps-prefix/lib/libz.so.1
  libpng16.so.16=> /home/REDACTED/UAPE/.cache/rendering-deps-prefix/lib/libpng16.so.16
  libpixman-1.so.0 => /home/REDACTED/UAPE/.cache/rendering-deps-prefix/lib/x86_64-linux-gnu/libpixman-1.so.0
  libc.so.6, libm.so.6 => system
```

Full closure resolves from the prefix (no system cairo/pixman present in this sandbox;
system `libpng16-16 1.6.39-2+deb12u5` exists but is **not** selected — RUNPATH wins).
Import check: `pycairo 1.29.2 / cairo 1.18.4` OK.

## 6. Portability note (unchanged from pre-Continue finding)

RUNPATH is absolute into this workspace path. The wheel alone is not portable: it needs
the prefix directories at the same path (or an equivalent file-hash-manifested native
archive + path registration). Hash alone is not a substitute for the files.
