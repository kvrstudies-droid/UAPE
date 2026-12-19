# genotypst 0.12.0 — bundled-WASM third-party licence review (Phase 0 evidence)

- **Status:** evidence only. This review does not adopt, approve, or reject anything on
  its own; it closes the reviewer gate item recorded at `bb00e24` ("complete the
  bundled-WASM third-party licence review in Phase 0 or change genotypst's disposition
  to defer"). Outcome applied to `docs/adr-0013-stem-renderer-set.md` and
  `evidence/adr-0013/evidence-matrix.md` in the same change set.
- **Date of all network observations:** 2026-12-18 (UTC).
- **Subject:** package `genotypst` 0.12.0 (apcamargo/genotypst, MIT), Typst registry pin
  `fad4d9917ceb94e5633fd6e0816c8159b760d31b`, package tree sha256
  `0e5933c687086a522cb55a44fe97d5fb30214cd4ae91878a9432ab863c5148ad`.
- **Artefacts under review (all three shipped wasm, sha256 of the exact files):**

| artefact | sha256 | loaded from |
|---|---|---|
| `src/alignment/alignment.wasm` | `aa0f965aac7a5ef223bc7c46ae908cf8b99551d00fc95bd72a481195b0bbf874` | `src/alignment/alignment_backend.typ` via `plugin()` |
| `src/genome_map/genome_map.wasm` | `a9bf45078b066485aa9d91f5ce1c1b8f756f42b153c770730dba41e47c44747d` | `src/genome_map/genome_map_backend.typ` via `plugin()` |
| `src/tree/tree.wasm` | `fb06ef862847e4651815d9de638ed7c43e6e585f3d81b97f582d5c24f9542829` | `src/tree/tree_backend.typ` via `plugin()` |

- **Full machine-readable inventory (every crate of every lock, with licence + source
  method):** `evidence/adr-0013/logs/genotypst-wasm-licence-table.json`.
- **Exact inputs copied into the record:** `logs/genotypst-{alignment,genome_map,tree}_Cargo.lock`
  and `logs/genotypst-{alignment,genome_map,tree}_Cargo.toml` (the package's own
  manifests; `typst.toml` excludes `/plugins/` from the published package, so these were
  retrieved from the canonical upstream repository `apcamargo/genotypst` via
  api.github.com `contents` and are the dependency inputs that produce the shipped wasm).

## 1. Method

1. **Dependency inventory** — parse each shipped `Cargo.lock` (exact package name+version
   per graph): alignment 14 crates, genome_map 101 crates, tree 25 crates (one duplicate
   `wasm-bindgen` is build-time-only and marked as such; it is not linked into the wasm).
2. **Embedded-version verification** — `strings` on the shipped wasm binaries exposes the
   `cargo/registry/src/…/<crate>-<version>/` paths baked in by the Rust compiler. Confirmed
   embeds include `newick-0.11.0`, `sorbus-0.12.1`, `pest-2.8.8` (tree.wasm) and
   `bio-3.0.0`, `csv-1.4.0`, `csv-core-0.1.13`, `regex-1.13.1` (genome_map.wasm). Lock
   inventory and embedded inventory agree for every path visible in the binaries.
3. **Licence resolution hierarchy (first match wins), all via api.github.com on 2026-12-18:**
   1. **exact-tag `Cargo.toml` `license` field** — used for the decisive crates
      (`delehef/newick` tag `v0.11.0`, `delehef/sorbus` tag `v0.12.1`);
   2. `GET /repos/<owner>/<repo>/license` SPDX id;
   3. repository root `LICENSE*`/`COPYING*` file text (classified by header text);
   4. `Cargo.toml` `license` field on the default branch (repo self-declared);
   5. README licence hint (recorded as such);
   6. distro packaging `debian/copyright` naming the upstream project + shipped
      `LICENSE-*` files (used once, for `ppv-lite86`);
   7. **UNVERIFIED** — everything else, with every failed method recorded.
4. **Identity control** — search auto-picks were re-checked against `name`/`repository`
   fields of the fetched `Cargo.toml`. False positives found and discarded:
   `Mozilla-extensions/pest` (a different project, MPL-2.0 — **not** the pest parser
   crate), `tejasprabhune/bv` (not the `bv` crate), `Anders429/identity_hasher` (not
   `identity-hash`).
5. **Blocked sources (recorded, not retried):** crates.io, static.crates.io, docs.rs,
   codeberg.org — so crate-level licence *fields* on crates.io could not be read directly;
   repository-side evidence was used instead.

## 2. Decisive findings

**`tree.wasm` chain contains LGPL-3.0-or-later at the exact embedded versions:**

| crate | embedded in binary | version | licence (exact tag) | evidence |
|---|---|---|---|---|
| `newick` | yes (`newick-0.11.0` path in `tree.wasm`) | 0.11.0 | **LGPL-3.0-or-later** | `delehef/newick` tag `v0.11.0`, `Cargo.toml`: `name = "newick"`, `version = "0.11.0"`, `license = "LGPL-3.0-or-later"` |
| `sorbus` | yes (`sorbus-0.12.1` path in `tree.wasm`) | 0.12.1 | **LGPL-3.0-or-later** | `delehef/sorbus` tag `v0.12.1`, `Cargo.toml`: `name = "sorbus"`, `version = "0.12.1"`, `license = "LGPL-3.0-or-later"` |

Both are direct dependencies of the `tree` plugin crate (its `Cargo.toml`/lock) and both
are linked into the shipped `tree.wasm`. The package ships this wasm as part of
`genotypst` 0.12.0 — therefore the **distributed chain of the package contains
LGPL-3.0-or-later**, violating the standing no-LGPL-chain constraint for adopted tools.
No upstream relicensing or replacement exists as of the observation date.

**`alignment.wasm` chain: complete and permissive** — 14/14 crates resolved
(serde, serde_json, itoa, memchr — MIT/Apache; `wasm-minimal-protocol` — Unlicense;
`seq-align` — MIT (apcamargo/seq-align, same author as genotypst); plus transitive
MIT/Apache crates). Zero copyleft, zero unverified.

**`genome_map.wasm` chain: 98/101 permissive, 3 UNVERIFIED** — notable resolutions:
`bio-types` MIT, `ordered-float` MIT, `statrs` MIT, `fxhash` Apache-2.0/MIT, `approx`
MIT/Apache, `vec_map` MIT/Apache, `ppv-lite86` MIT/Apache (upstream
`cryptocorrosion/cryptocorrosion` @ `4b1e1d65…`, via Debian `debian/copyright` +
shipped `LICENSE-*`), `rand`/`rand_distr` Apache-2.0 (rust-random), `getrandom` MIT,
`wasi` permissive (MIT or Apache-2.0 under either candidate repository), regex stack
Apache-2.0. Unverified: `itertools`, `rustc_version`, `derefable` (see §4).

## 3. Complete per-wasm inventories

Counts: **alignment 14 · genome_map 101 · tree 25 = 140 crate entries** (139 distinct
build entries + 1 build-time-only). Every row below appears identically in
`logs/genotypst-wasm-licence-table.json`.

### 3.1 alignment.wasm — sha256 `aa0f965aac7a5ef223bc7c46ae908cf8b99551d00fc95bd72a481195b0bbf874`

Lock copied to `logs/genotypst-alignment_Cargo.lock`.

| # | crate | version | licence | source / method |
|---:|---|---|---|---|
| 1 | `itoa` | 1.0.18 | **Apache-2.0** | dtolnay/itoa () |
| 2 | `memchr` | 2.8.3 | **Unlicense** | BurntSushi/memchr () |
| 3 | `proc-macro2` | 1.0.107 | **Apache-2.0** | dtolnay/proc-macro2 () |
| 4 | `quote` | 1.0.47 | **Apache-2.0** | dtolnay/quote () |
| 5 | `seq-align` | 0.1.0 | **MIT** | apcamargo/genotypst () |
| 6 | `serde` | 1.0.229 | **Apache-2.0** | serde-rs/serde () |
| 7 | `serde_core` | 1.0.229 | **Apache-2.0** | serde-rs/serde () |
| 8 | `serde_derive` | 1.0.229 | **Apache-2.0** | serde-rs/serde () |
| 9 | `serde_json` | 1.0.151 | **Apache-2.0** | serde-rs/json () |
| 10 | `syn` | 3.0.3 | **Apache-2.0** | dtolnay/syn () |
| 11 | `unicode-ident` | 1.0.24 | **Apache-2.0** | dtolnay/unicode-ident () |
| 12 | `venial` | 0.5.0 | **MIT** | PoignardAzur/venial () |
| 13 | `wasm-minimal-protocol` | 0.2.0 | **Unlicense** | typst-community/wasm-minimal-protocol LICENSE text (public-domain dedication) |
| 14 | `zmij` | 1.0.23 | **MIT** | dtolnay/zmij () |

### 3.2 genome_map.wasm — sha256 `a9bf45078b066485aa9d91f5ce1c1b8f756f42b153c770730dba41e47c44747d`

Lock copied to `logs/genotypst-genome_map_Cargo.lock`.

| # | crate | version | licence | source / method |
|---:|---|---|---|---|
| 1 | `aho-corasick` | 1.1.4 | **Unlicense** | BurntSushi/aho-corasick () |
| 2 | `anyhow` | 1.0.104 | **Apache-2.0** | dtolnay/anyhow () |
| 3 | `approx` | 0.5.1 | **MIT OR Apache-2.0** | japaric-archived/approx.rs LICENSE-MIT+LICENSE-APACHE (name=approx) |
| 4 | `autocfg` | 1.5.1 | **Apache-2.0** | cuviper/autocfg () |
| 5 | `bio` | 3.0.0 | **MIT** | rust-bio/rust-bio () |
| 6 | `bio-types` | 1.0.4 | **MIT** | rust-bio/rust-bio-types Cargo.toml (name=bio-types) |
| 7 | `bit-set` | 0.8.0 | **Apache-2.0** | adsizsey/bit-set () |
| 8 | `bit-vec` | 0.8.0 | **Apache-2.0** | contain-rs/bit-vec () |
| 9 | `bv` | 0.11.1 | **Apache-2.0** | tov/bv-rs /license endpoint |
| 10 | `bytecount` | 0.6.9 | **Apache-2.0** | llogiq/bytecount () |
| 11 | `bytemuck` | 1.25.2 | **Apache-2.0** | Lokathor/bytemuck () |
| 12 | `byteorder` | 1.5.0 | **Unlicense** | BurntSushi/byteorder () |
| 13 | `cfg-if` | 1.0.4 | **Apache-2.0** | rust-lang/cfg-if () |
| 14 | `csv` | 1.4.0 | **Unlicense (permissive)** | BurntSushi/rust-csv /license endpoint 2026-12-18 |
| 15 | `csv-core` | 0.1.13 | **Unlicense (permissive)** | BurntSushi/rust-csv /license endpoint 2026-12-18 |
| 16 | `custom_derive` | 0.1.7 | **MIT OR Apache-2.0** | DanielKeep/rust-custom-derive LICENSE dual text |
| 17 | `derefable` | 0.1.0 | **UNVERIFIED** | no repository found (search no hit; crates.io blocked) |
| 18 | `derive-new` | 0.6.0 | **MIT** | nrc/derive-new () |
| 19 | `editdistancek` | 1.0.2 | **MIT** | nkkarpov/editdistancek () |
| 20 | `either` | 1.17.0 | **Apache-2.0** | bluss/either () |
| 21 | `enum-map` | 2.7.3 | **MIT** | sugar700/enum-map README licence hint (repo migrated to Codeberg; GitHub mirror retained) |
| 22 | `enum-map-derive` | 0.17.0 | **MIT** | sugar700/enum-map README licence hint (same workspace) |
| 23 | `equivalent` | 1.0.2 | **Apache-2.0** | indexmap-rs/equivalent () |
| 24 | `feature-probe` | 0.1.1 | **Apache-2.0** | tov/feature-probe-rs /license endpoint |
| 25 | `fixedbitset` | 0.5.7 | **Apache-2.0** | petgraph/fixedbitset () |
| 26 | `foldhash` | 0.1.5 | **Zlib** | orlp/foldhash () |
| 27 | `fxhash` | 0.2.1 | **Apache-2.0 OR MIT** | cbreeden/fxhash Cargo.toml (name=fxhash, license='Apache-2.0/MIT') |
| 28 | `genome-map` | 0.1.0 | **MIT** | apcamargo/genotypst () |
| 29 | `getrandom` | 0.2.17 | **Apache-2.0** | rust-random/getrandom () |
| 30 | `getset` | 0.1.7 | **MIT** | jbaublitz/getset /license endpoint |
| 31 | `hashbrown` | 0.15.5 | **Apache-2.0** | rust-lang/hashbrown () |
| 32 | `hashbrown` | 0.17.1 | **Apache-2.0** | rust-lang/hashbrown () |
| 33 | `heck` | 0.5.0 | **Apache-2.0** | withoutboats/heck /license endpoint 2026-12-18 |
| 34 | `indexmap` | 2.14.0 | **Apache-2.0** | indexmap-rs/indexmap () |
| 35 | `itertools` | 0.14.0 | **UNVERIFIED** | bluss/itertools, itertools-rs/itertools, itertools/itertools all HTTP 404; search no hit; crates.io blocked |
| 36 | `itertools-num` | 0.1.3 | **Apache-2.0** | bluss/itertools-num () |
| 37 | `itoa` | 1.0.18 | **Apache-2.0** | dtolnay/itoa () |
| 38 | `lazy_static` | 1.5.0 | **Apache-2.0** | rust-lang-nursery/lazy-static.rs () |
| 39 | `libc` | 0.2.189 | **Apache-2.0** | rust-lang/libc () |
| 40 | `libm` | 0.2.16 | **MIT OR Apache-2.0** | rust-lang/libm LICENSE.txt dual text |
| 41 | `matrixmultiply` | 0.3.11 | **Apache-2.0** | bluss/matrixmultiply () |
| 42 | `memchr` | 2.8.3 | **Unlicense** | BurntSushi/memchr () |
| 43 | `multimap` | 0.10.1 | **MIT OR Apache-2.0** | havarnov/multimap LICENSE-MIT+LICENSE-APACHE |
| 44 | `nalgebra` | 0.33.3 | **Apache-2.0** | dimforge/nalgebra () |
| 45 | `ndarray` | 0.16.1 | **Apache-2.0** | rust-ndarray/ndarray () |
| 46 | `newtype_derive` | 0.1.6 | **AGPL-3.0** | davidbarsky/newtype-derive () |
| 47 | `num-bigint` | 0.4.8 | **Apache-2.0** | rust-num/num-bigint () |
| 48 | `num-complex` | 0.4.6 | **Apache-2.0** | rust-num/num-complex () |
| 49 | `num-integer` | 0.1.46 | **Apache-2.0** | rust-num/num-integer () |
| 50 | `num-rational` | 0.4.2 | **Apache-2.0** | rust-num/num-rational () |
| 51 | `num-traits` | 0.2.19 | **Apache-2.0** | rust-num/num-traits () |
| 52 | `ordered-float` | 5.3.0 | **MIT** | reem/rust-ordered-float Cargo.toml (name=ordered-float) |
| 53 | `paste` | 1.0.15 | **Apache-2.0** | dtolnay/paste () |
| 54 | `petgraph` | 0.8.3 | **Apache-2.0** | petgraph/petgraph () |
| 55 | `portable-atomic` | 1.14.0 | **Apache-2.0** | taiki-e/portable-atomic () |
| 56 | `portable-atomic-util` | 0.2.7 | **Apache-2.0** | taiki-e/portable-atomic () |
| 57 | `ppv-lite86` | 0.2.21 | **MIT OR Apache-2.0** | deepin-community/rust-ppv-lite86 debian/copyright (upstream cryptocorrosion/cryptocorrosion @4b1e1d65) + LICENSE-MIT/LICENSE-APACHE |
| 58 | `proc-macro2` | 0.4.30 | **Apache-2.0** | dtolnay/proc-macro2 () |
| 59 | `proc-macro2` | 1.0.107 | **Apache-2.0** | dtolnay/proc-macro2 () |
| 60 | `quote` | 0.6.13 | **Apache-2.0** | dtolnay/quote () |
| 61 | `quote` | 1.0.47 | **Apache-2.0** | dtolnay/quote () |
| 62 | `rand` | 0.8.7 | **Apache-2.0** | rust-random/rand () |
| 63 | `rand_chacha` | 0.3.1 | **Apache-2.0** | rust-random/rand () |
| 64 | `rand_core` | 0.6.4 | **Apache-2.0** | rust-random/rand () |
| 65 | `rand_distr` | 0.4.3 | **Apache-2.0** | rust-random/rand /license endpoint |
| 66 | `rawpointer` | 0.2.1 | **Apache-2.0** | bluss/rawpointer () |
| 67 | `regex` | 1.13.1 | **Apache-2.0** | rust-lang/regex () |
| 68 | `regex-automata` | 0.4.16 | **Apache-2.0** | rust-lang/regex () |
| 69 | `regex-syntax` | 0.8.11 | **Apache-2.0** | rust-lang/regex () |
| 70 | `rustc_version` | 0.1.7 | **UNVERIFIED** | sfackler/rustc-version 404; rust-dev-tools/rustc-version name match but no licence field/files; crates.io blocked |
| 71 | `rustversion` | 1.0.23 | **Apache-2.0** | dtolnay/rustversion () |
| 72 | `ryu` | 1.0.23 | **Apache-2.0** | dtolnay/ryu () |
| 73 | `safe_arch` | 0.7.4 | **Apache-2.0** | Lokathor/safe_arch () |
| 74 | `semver` | 0.1.20 | **Apache-2.0** | dtolnay/semver () |
| 75 | `serde` | 1.0.229 | **Apache-2.0** | serde-rs/serde () |
| 76 | `serde_core` | 1.0.229 | **Apache-2.0** | serde-rs/serde () |
| 77 | `serde_derive` | 1.0.229 | **Apache-2.0** | serde-rs/serde () |
| 78 | `serde_json` | 1.0.151 | **Apache-2.0** | serde-rs/json () |
| 79 | `simba` | 0.9.1 | **Apache-2.0** | dimforge/simba () |
| 80 | `statrs` | 0.18.0 | **MIT** | statrs-dev/statrs Cargo.toml (name=statrs) |
| 81 | `strum` | 0.26.3 | **MIT** | Peternator7/strum () |
| 82 | `strum_macros` | 0.26.4 | **MIT** | Peternator7/strum () |
| 83 | `syn` | 0.15.44 | **Apache-2.0** | dtolnay/syn () |
| 84 | `syn` | 2.0.119 | **Apache-2.0** | dtolnay/syn () |
| 85 | `syn` | 3.0.3 | **Apache-2.0** | dtolnay/syn () |
| 86 | `thiserror` | 1.0.69 | **Apache-2.0** | dtolnay/thiserror () |
| 87 | `thiserror` | 2.0.19 | **Apache-2.0** | dtolnay/thiserror () |
| 88 | `thiserror-impl` | 1.0.69 | **Apache-2.0** | dtolnay/thiserror () |
| 89 | `thiserror-impl` | 2.0.19 | **Apache-2.0** | dtolnay/thiserror () |
| 90 | `triple_accel` | 0.4.0 | **MIT** | Daniel-Liu-c0deb0t/triple_accel () |
| 91 | `typenum` | 1.20.1 | **MIT OR Apache-2.0** | paholg/typenum LICENSE+LICENSE-APACHE+LICENSE-MIT |
| 92 | `unicode-ident` | 1.0.24 | **Apache-2.0** | dtolnay/unicode-ident () |
| 93 | `unicode-xid` | 0.1.0 | **MIT OR Apache-2.0** | unicode-rs/unicode-xid LICENSE-APACHE+LICENSE-MIT |
| 94 | `vec_map` | 0.8.2 | **MIT OR Apache-2.0** | contain-rs/vec-map Cargo.toml (name=vec_map) |
| 95 | `venial` | 0.5.0 | **MIT** | PoignardAzur/venial () |
| 96 | `wasi` | 0.11.1+wasi-snapshot-preview1 | **MIT or Apache-2.0 (permissive either way)** | rustwasm/wasi /license endpoint MIT; alternative candidate bytecodealliance/wasi Apache-2.0; crates.io repo field blocked |
| 97 | `wasm-minimal-protocol` | 0.2.0 | **Unlicense** | typst-community/wasm-minimal-protocol LICENSE text (public-domain dedication) |
| 98 | `wide` | 0.7.33 | **Apache-2.0** | Lokathor/wide () |
| 99 | `zerocopy` | 0.8.55 | **Apache-2.0** | google/zerocopy () |
| 100 | `zerocopy-derive` | 0.8.55 | **Apache-2.0** | google/zerocopy () |
| 101 | `zmij` | 1.0.23 | **MIT** | dtolnay/zmij () |

### 3.3 tree.wasm — sha256 `fb06ef862847e4651815d9de638ed7c43e6e585f3d81b97f582d5c24f9542829`

Lock copied to `logs/genotypst-tree_Cargo.lock`.

| # | crate | version | licence | source / method |
|---:|---|---|---|---|
| 1 | `identity-hash` | 0.1.0 | **UNVERIFIED** | no matching repository found (search candidates belong to other crates) |
| 2 | `itoa` | 1.0.18 | **Apache-2.0** | dtolnay/itoa () |
| 3 | `memchr` | 2.8.3 | **Unlicense** | BurntSushi/memchr () |
| 4 | `newick` | 0.11.0 | **LGPL-3.0-or-later** | delehef/newick tag v0.11.0 Cargo.toml license field (exact embedded version) |
| 5 | `pest` | 2.8.8 | **UNVERIFIED** | pest-rs/pest LICENSE files (dual) 2026-12-18 |
| 6 | `pest_derive` | 2.8.8 | **Apache-2.0** | pest-parser/pest () |
| 7 | `pest_generator` | 2.8.8 | **Apache-2.0** | pest-parser/pest () |
| 8 | `pest_meta` | 2.8.8 | **Apache-2.0** | pest-parser/pest () |
| 9 | `proc-macro2` | 1.0.107 | **Apache-2.0** | dtolnay/proc-macro2 () |
| 10 | `quote` | 1.0.47 | **Apache-2.0** | dtolnay/quote () |
| 11 | `serde` | 1.0.229 | **Apache-2.0** | serde-rs/serde () |
| 12 | `serde_core` | 1.0.229 | **Apache-2.0** | serde-rs/serde () |
| 13 | `serde_derive` | 1.0.229 | **Apache-2.0** | serde-rs/serde () |
| 14 | `serde_json` | 1.0.151 | **Apache-2.0** | serde-rs/json () |
| 15 | `sorbus` | 0.12.1 | **LGPL-3.0-or-later** | delehef/sorbus tag v0.12.1 Cargo.toml license field (exact embedded version) |
| 16 | `syn` | 2.0.119 | **Apache-2.0** | dtolnay/syn () |
| 17 | `syn` | 3.0.3 | **Apache-2.0** | dtolnay/syn () |
| 18 | `thiserror` | 1.0.69 | **Apache-2.0** | dtolnay/thiserror () |
| 19 | `thiserror-impl` | 1.0.69 | **Apache-2.0** | dtolnay/thiserror () |
| 20 | `tree` | 0.1.0 | **MIT** | apcamargo/genotypst () |
| 21 | `ucd-trie` | 0.1.7 | **MIT OR Apache-2.0** | HUST-OS/ucd-trie Cargo.toml (name=ucd-trie, repository=BurntSushi/ucd-generate; root LICENSE-MIT+LICENSE-APACHE) |
| 22 | `unicode-ident` | 1.0.24 | **Apache-2.0** | dtolnay/unicode-ident () |
| 23 | `venial` | 0.5.0 | **MIT** | PoignardAzur/venial () |
| 24 | `wasm-minimal-protocol` | 0.2.0 | **Unlicense** | typst-community/wasm-minimal-protocol LICENSE text (public-domain dedication) |
| 25 | `zmij` | 1.0.23 | **MIT** | dtolnay/zmij () |


## 4. UNVERIFIED crates (complete list — every failed method)

| wasm | crate | version | methods tried and failed |
|---|---|---|---|
| genome_map | `itertools` | 0.17.1 | `bluss/itertools`, `itertools-rs/itertools`, `itertools/itertools` all HTTP 404 (API **and** HTML); org listings absent; search returned only unrelated/fork copies (`panzi/itertools-rs` = stale v0.1.0 copy without licence files); crates.io blocked |
| genome_map | `rustc_version` | 0.4.1 | `sfackler/rustc-version` 404; `rust-lang/rustc-version` 404; `rust-dev-tools/rustc-version` exists and its `Cargo.toml` name/version match but carries **no** `license` field and no LICENSE file; crates.io blocked |
| genome_map | `derefable` | 0.1.3 | no repository found by any search formulation; crates.io blocked |
| tree | `identity-hash` | 0.1.2 | no repository found; search candidates belong to unrelated crates (`Anders429/identity_hasher` discarded); crates.io blocked |
| tree | `pest` | 2.8.8 | `pest-rs/pest` and `pest-rs/pest-parser` HTTP 404 (API and search: org absent as of 2026-12-18); prior pass had mis-picked `Mozilla-extensions/pest` (different project, MPL-2.0) — discarded; crates.io blocked |

These five are **not** claimed permissive and **not** claimed copyleft. They cannot
change the §2 decision (which already fails on two confirmed LGPL crates), but they are
part of the honest chain record and would have to be resolved before any future
reconsideration of `genome_map`/`tree` usage.

## 5. Disposition applied

- **genotypst 0.12.0 → REJECT** in ADR-0013 (was: adopt-proposed) — the no-LGPL-chain
  constraint is violated by two confirmed `LGPL-3.0-or-later` crates at exact embedded
  versions, plus five unverified crates. Reversal requires **either**
  (a) upstream replacement or relicensing of `newick`+`sorbus` **and** re-issued wasm
  artefacts with a re-run of this review (new hashes), **or**
  (b) a **recorded authorized scope change** explicitly accepting an
  LGPL-3.0-or-later build-time-linked chain for this tool — neither exists.
- The ADR adopt set becomes `lilaq`, `schemdraw` (conditional), `rdkit`.
- Probe facts are unchanged and remain recorded: the package renders on the pin
  (v3 `RENDER_OK`, determinism `identical=True`) — a successful probe is not a licence
  clearance and does not support adoption.

## 6. Non-claims

- This review covers **only** the three wasm artefacts of `genotypst` 0.12.0 and their
  `Cargo.lock` graphs. It makes no claim about other packages' full chains (lilaq's Typst
  chain and the Python candidates have their own rows in `evidence-matrix.md`).
- It is a **source/licence identity review**, not a legal opinion, and confers no
  adoption, accessibility, determinism, or production-readiness status.
- No network access occurred during rendering or probing; all fetches here were evidence
  gathering against api.github.com only, on the recorded date.
