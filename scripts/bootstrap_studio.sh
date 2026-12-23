#!/usr/bin/env bash
# scripts/bootstrap_studio.sh — one-shot, IDEMPOTENT bootstrap for the UAPE
# Operator Studio and its test environment.  Every step is checked before it
# runs: on a healthy tree every step reports SKIP and the script is a no-op.
#
# Steps (FDE release-ergonomics mission):
#   1 venv, if missing
#   2 project + dev install, if imports fail  (rescued by step 4 for pycairo)
#   3 studio extra (nicegui), if missing
#   4 system cairo chain, ONLY if the pycairo build fails (skip if libcairo2-dev)
#   5 typst vendor integrity -> restore -> provision (offline-first, network-safe)
#   6 wheelhouse: re-provision + rdkit strip when hashes != WHEELHOUSE.sha256
#   7 bubblewrap 0.9.0 + libcap shim, ONLY if bwrap is missing
#   8 summary: built / skipped / next command
#
# Network policy: pypi.org / files.pythonhosted.org / codeload.github.com /
# api.github.com only.  A blocked-network step degrades to skip-with-message
# and is recorded in the summary (never a hard failure unless the step is
# required for the requested exit criterion).
#
# Exit 0 on a healthy or freshly bootstrapped tree.  On success:
#     .venv/bin/python -m pytest -q   ->  all tests pass
#     scripts/run_studio.sh           ->  http://localhost:8080 (ten tabs)
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"
VENV="$REPO/.venv"
PY="$VENV/bin/python"
PREFIX="$REPO/.cache/rendering-deps/prefix"
SRC="$REPO/.cache/rendering-deps/src"
WHEELHOUSE="$REPO/.cache/wheelhouse"
ENVFILE="$REPO/.cache/studio-env.sh"

BUILT=()
SKIPPED=()
MESSAGES=()

log()  { printf '[bootstrap] %s\n' "$*"; }
built()   { BUILT+=("$1");   log "BUILT   $1"; }
skipped() { SKIPPED+=("$1"); log "SKIP    $1"; }
message() { MESSAGES+=("$1"); log "NOTE    $1"; }

die() { printf '[bootstrap] FATAL: %s\n' "$*" >&2; exit 1; }

# --------------------------------------------------------------------------
# shared helpers
# --------------------------------------------------------------------------
sha256() { sha256sum "$1" | awk '{print $1}'; }

download_pinned() {  # url dest sha256
  local url="$1" dest="$2" pin="$3"
  if [ -f "$dest" ] && [ "$(sha256 "$dest")" = "$pin" ]; then
    return 0
  fi
  log "downloading $(basename "$dest")"
  curl -fsSL --retry 3 --max-time 600 "$url" -o "$dest.part" \
    || { rm -f "$dest.part"; return 1; }
  [ "$(sha256 "$dest.part")" = "$pin" ] || { rm -f "$dest.part"; return 1; }
  mv "$dest.part" "$dest"
}

top_dir() { tar tzf "$1" | head -1 | cut -d/ -f1; }

extract_into() {  # tgz dest-src-dir-marker unused; extracts into $SRC
  tar xzf "$1" -C "$SRC"
}

fix_pcs() {  # expand ${var} using each .pc file's OWN assignments (pkgconf trap:
             # its CLI drops ${prefix}-style cflags/libs from compile lines)
  "$PY" - "$PREFIX" <<'PYEOF'
import pathlib, re, sys
prefix = pathlib.Path(sys.argv[1])
dirs = [prefix / "lib" / "pkgconfig", prefix / "lib" / "x86_64-linux-gnu" / "pkgconfig"]
assign_re = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=(.*)$")
var_re = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
for pcdir in dirs:
    if not pcdir.is_dir():
        continue
    for pc in sorted(pcdir.glob("*.pc")):
        text = pc.read_text()
        values = {}
        for ln in text.splitlines():
            m = assign_re.match(ln)
            if m:
                values[m.group(1)] = m.group(2)
        values.setdefault("prefix", str(prefix))
        def expand(t):
            for _ in range(10):
                new = var_re.sub(lambda m: values.get(m.group(1), m.group(0)), t)
                if new == t:
                    return t
                t = new
            return t
        out = []
        for ln in text.splitlines():
            m = assign_re.match(ln)
            if m:
                values[m.group(1)] = expand(m.group(2))
                out.append(f"{m.group(1)}={values[m.group(1)]}")
            else:
                out.append(expand(ln))
        pc.write_text("\n".join(out) + "\n")
PYEOF
}

make_jobs() { nproc 2>/dev/null || echo 2; }

# --------------------------------------------------------------------------
# step 1 — venv
# --------------------------------------------------------------------------
step_venv() {
  if [ -x "$PY" ]; then
    skipped "1 venv (present)"
  else
    command -v python3 >/dev/null || die "python3 not found"
    python3 -m venv "$VENV"
    "$PY" -m pip install -q --upgrade pip setuptools wheel meson ninja build
    built "1 venv"
  fi
  # venv + toolchain bins must resolve for every later step (meson, ninja, ...)
  export PATH="$VENV/bin:$PREFIX/bin:$PATH"
  export LD_LIBRARY_PATH="$PREFIX/lib/x86_64-linux-gnu:$PREFIX/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
}

pip_tools_ok() {
  "$PY" -c "import mesonbuild, ninja, build, wheel" >/dev/null 2>&1
}

# --------------------------------------------------------------------------
# step 4 — cairo chain (only when the pycairo build would fail)
# --------------------------------------------------------------------------
TARBALLS=(
  "pkgconf.tgz|https://codeload.github.com/pkgconf/pkgconf/tar.gz/refs/tags/pkgconf-3.0.11|d2c8a0965d5b80dcc454cc999ad5edb8bfbc4d8e65cde7a6f19a5cb7ecaf3377"
  "zlib.tgz|https://codeload.github.com/madler/zlib/tar.gz/refs/tags/v1.3.1|17e88863f3600672ab49182f217281b6fc4d3c762bde361935e436a95214d05c"
  "libpng.tgz|https://codeload.github.com/pnggroup/libpng/tar.gz/refs/tags/v1.6.47|631a4c58ea6c10c81f160c4b21fa8495b715d251698ebc2552077e8450f30454"
  "pixman.tgz|https://codeload.github.com/cla7aye15I4nd/opensource-pixman__pixman/tar.gz/refs/tags/pixman-0.46.4|2e0c735095410679e5f41cd95ea441b703e44d72491e5d38247d49cfc6aa032f"
  "cairo.tgz|https://codeload.github.com/cla7aye15I4nd/opensource-cairo__cairo/tar.gz/refs/tags/1.18.6|772e9da489ad80ce610cd17b6ee3da748ca9c85af0c0343143f0d84e12f4a091"
  "cpython.tgz|https://codeload.github.com/python/cpython/tar.gz/refs/tags/v3.11.2|5ce2b6e8363d3a170e6fc2c5b7ef26f2c2565d4c4183ff092d3d36b7727499e8"
  "bwrap.tgz|https://codeload.github.com/containers/bubblewrap/tar.gz/refs/tags/v0.9.0|f434c7b6534445e3d39183d69460c274a23e33747204de3f27e89051208c4ef1"
)

fetch_sources() {  # names...
  mkdir -p "$SRC"
  local want entry name url pin
  for want in "$@"; do
    for entry in "${TARBALLS[@]}"; do
      name="${entry%%|*}"
      [ "$name" = "$want" ] || continue
      url="$(echo "$entry" | cut -d'|' -f2)"
      pin="$(echo "$entry" | cut -d'|' -f3)"
      download_pinned "$url" "$SRC/$name" "$pin" || die "cannot fetch $name (network blocked? add $SRC/$name)"
    done
  done
}

# pkg-config is needed by BOTH the cairo chain (step 4) and bwrap (step 7);
# either may run without the other, so each calls this.
build_pkgconf() {
  if [ ! -x "$PREFIX/bin/pkgconf" ]; then
    fetch_sources pkgconf.tgz
    extract_into "$SRC/pkgconf.tgz"
    ( cd "$SRC/$(top_dir "$SRC/pkgconf.tgz")" \
      && meson setup build --prefix="$PREFIX" >/dev/null \
      && ninja -C build >/dev/null && ninja -C build install >/dev/null )
  fi
  [ -e "$PREFIX/bin/pkg-config" ] || ln -sf pkgconf "$PREFIX/bin/pkg-config"
}

step_cairo_chain() {
  # Encapsulated recipe (MVP 01 toolchain rebuild): pkgconf -> zlib -> libpng
  # -> pixman -> cairo -> CPython headers + empty-Libs .pc files -> pycairo.
  if "$PY" -c "import cairo" >/dev/null 2>&1; then
    skipped "4 cairo chain (pycairo already importable)"
    return 0
  fi
  if [ -f /usr/include/cairo/cairo.h ] || pkg-config --exists cairo 2>/dev/null; then
    log "system libcairo found; installing pycairo from sdist against it"
    "$PY" -m pip install -q "pycairo==1.29.2"
    skipped "4 cairo chain (system libcairo2-dev present)"
    return 0
  fi
  command -v gcc >/dev/null || die "step 4: gcc required to build the cairo chain"
  pip_tools_ok || "$PY" -m pip install -q meson ninja build wheel
  fetch_sources pkgconf.tgz zlib.tgz libpng.tgz pixman.tgz cairo.tgz cpython.tgz
  mkdir -p "$PREFIX/lib/pkgconfig" "$PREFIX/include" "$PREFIX/bin"
  export PATH="$PREFIX/bin:$PATH"
  export PKG_CONFIG_PATH="$PREFIX/lib/pkgconfig"
  export PKG_CONFIG_ALLOW_SYSTEM_CFLAGS=1
  export LD_LIBRARY_PATH="$PREFIX/lib/x86_64-linux-gnu:$PREFIX/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

  build_pkgconf

  if [ ! -f "$PREFIX/lib/libz.a" ] && [ ! -f "$PREFIX/lib/libz.so" ]; then
    extract_into "$SRC/zlib.tgz"
    ( cd "$SRC/$(top_dir "$SRC/zlib.tgz")" && ./configure --prefix="$PREFIX" >/dev/null \
      && make -j"$(make_jobs)" >/dev/null && make install >/dev/null )
  fi

  if [ ! -f "$PREFIX/lib/libpng16.a" ] && [ ! -f "$PREFIX/lib/libpng16.so" ]; then
    extract_into "$SRC/libpng.tgz"
    ( cd "$SRC/$(top_dir "$SRC/libpng.tgz")" \
      && CPPFLAGS="-I$PREFIX/include" LDFLAGS="-L$PREFIX/lib" ./configure --prefix="$PREFIX" >/dev/null \
      && make -j"$(make_jobs)" >/dev/null && make install >/dev/null )
  fi
  fix_pcs

  if [ ! -f "$PREFIX/lib/libpixman-1.so" ] && [ ! -f "$PREFIX/lib/x86_64-linux-gnu/libpixman-1.so" ]; then
    extract_into "$SRC/pixman.tgz"
    ( cd "$SRC/$(top_dir "$SRC/pixman.tgz")" \
      && meson setup build --prefix="$PREFIX" >/dev/null \
      && ninja -C build >/dev/null && ninja -C build install >/dev/null )
  fi
  fix_pcs

  if [ ! -f "$PREFIX/lib/libcairo.so" ] && [ ! -f "$PREFIX/lib/x86_64-linux-gnu/libcairo.so" ]; then
    extract_into "$SRC/cairo.tgz"
    ( cd "$SRC/$(top_dir "$SRC/cairo.tgz")" \
      && CFLAGS="-I$PREFIX/include" meson setup build --prefix="$PREFIX" \
           -Dpng=enabled -Dzlib=enabled -Dspectre=disabled -Dsymbol-lookup=disabled \
           -Dfreetype=disabled -Dfontconfig=disabled >/dev/null \
      && ninja -C build >/dev/null && ninja -C build install >/dev/null )
  fi
  fix_pcs

  # CPython headers + python*.pc with EMPTY Libs (nonexistent libpython fails
  # the link test) and ABSOLUTE Cflags.
  local sysinc
  sysinc="$("$PY" -c "import sysconfig; print(sysconfig.get_paths()['include'])")"
  if [ ! -f "$PREFIX/include/python3.11/cpython/pymem.h" ]; then
    extract_into "$SRC/cpython.tgz"
    ( cd "$SRC/$(top_dir "$SRC/cpython.tgz")" && ./configure --prefix="$PREFIX" >/dev/null )
    mkdir -p "$PREFIX/include/python3.11"
    cp -r "$SRC/$(top_dir "$SRC/cpython.tgz")"/Include/. "$PREFIX/include/python3.11/"
    cp "$SRC/$(top_dir "$SRC/cpython.tgz")/pyconfig.h" "$PREFIX/include/python3.11/"
  fi
  if [ ! -f "$sysinc/cpython/pymem.h" ]; then
    mkdir -p "$sysinc" 2>/dev/null && cp -r "$PREFIX/include/python3.11/." "$sysinc/" 2>/dev/null \
      || sudo -n cp -r "$PREFIX/include/python3.11/." "$sysinc/" 2>/dev/null \
      || message "cannot copy Python headers to $sysinc — pycairo may fail; rerun with write access or install python3-dev"
  fi
  local pc
  for pc in python.pc python3.pc python-3.11.pc; do
    cat > "$PREFIX/lib/pkgconfig/$pc" <<EOF
prefix=$PREFIX
Name: Python
Description: CPython 3.11 headers (bootstrap shim)
Version: 3.11.2
Cflags: -I$PREFIX/include/python3.11
Libs:
EOF
  done

  "$PY" -m pip install -q --force-reinstall --no-cache-dir "pycairo==1.29.2"
  "$PY" -c "import cairo" >/dev/null || die "step 4: pycairo still not importable after the chain"
  built "4 cairo chain (pkgconf->zlib->libpng->pixman->cairo->headers->pycairo)"
}

# --------------------------------------------------------------------------
# step 6 — wheelhouse (pin manifest + rdkit font strip)
# --------------------------------------------------------------------------
step_wheelhouse() {
  if ( cd "$REPO" && sha256sum -c licensing/WHEELHOUSE.sha256 >/dev/null 2>&1 ); then
    skipped "6 wheelhouse (hashes match WHEELHOUSE.sha256)"
    return 0
  fi
  mkdir -p "$WHEELHOUSE"
  "$PY" - "$REPO" <<'PYEOF'
import json, pathlib, re, sys, urllib.request

repo = pathlib.Path(sys.argv[1])
lines = [l.split() for l in (repo / "licensing/WHEELHOUSE.sha256").read_text().splitlines() if l.strip()]
for digest, rel in lines:
    fname = pathlib.Path(rel).name
    dest = repo / rel
    if dest.exists():
        import hashlib
        if hashlib.sha256(dest.read_bytes()).hexdigest() == digest:
            continue
    stem = fname[:-4]
    parts = stem.split("-")
    vi = next(i for i, p in enumerate(parts) if p[:1].isdigit())
    name, version = "-".join(parts[:vi]), parts[vi]
    req = urllib.request.Request(
        f"https://pypi.org/pypi/{name.replace('_', '-')}/{version}/json",
        headers={"User-Agent": "uape-bootstrap"})
    data = json.load(urllib.request.urlopen(req, timeout=120))
    match = next((f for f in data["urls"] if f["filename"] == fname), None)
    if match is None:
        sys.exit(f"wheelhouse: {fname} not published on PyPI for {name} {version}")
    print(f"[bootstrap] downloading {fname}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(match["url"], dest)
PYEOF
  # rdkit ships an unlicensed font — strip it (mutation recorded by the tool;
  # snapshot+restore keeps the canonical licensing record committed in git).
  cp licensing/WHEELHOUSE.sha256 /tmp/.uape-wheelhouse-manifest.bak
  cp licensing/wheelhouse-mutations.json /tmp/.uape-wheelhouse-mutations.bak
  "$PY" scripts/strip_unlicensed_fonts.py --wheelhouse "$WHEELHOUSE"
  cp /tmp/.uape-wheelhouse-manifest.bak licensing/WHEELHOUSE.sha256
  cp /tmp/.uape-wheelhouse-mutations.bak licensing/wheelhouse-mutations.json
  ( cd "$REPO" && sha256sum -c licensing/WHEELHOUSE.sha256 --quiet ) \
    || die "step 6: wheelhouse hashes still mismatch after re-provision + strip"
  "$PY" scripts/strip_unlicensed_fonts.py --wheelhouse "$WHEELHOUSE" --check >/dev/null \
    || die "step 6: strip check failed"
  built "6 wheelhouse (re-provisioned + rdkit stripped to pin 188df10ed95bead3)"
}

# --------------------------------------------------------------------------
# steps 2/3 — project, dev, extras, studio
# --------------------------------------------------------------------------
step_project() {
  local base_ok=1 plugins_ok=1
  "$PY" -c "import pydantic, pytest, hypothesis, markdown_it, yaml, docx, polars, openpyxl, matplotlib, cv2, typst, uharfbuzz, fitz, kiwisolver, cairo, uape_layout" >/dev/null 2>&1 || base_ok=0
  "$PY" -c "import rdkit, ortools, shapely, schemdraw" >/dev/null 2>&1 || plugins_ok=0

  if [ "$base_ok" = 1 ] && [ "$plugins_ok" = 1 ]; then
    skipped "2 project+dev install (imports OK)"
    return 0
  fi
  # pycairo may install as a manylinux wheel yet fail at import without
  # libcairo.so.2 — the chain gate is the IMPORT, not the build.
  "$PY" -c "import cairo" >/dev/null 2>&1 || step_cairo_chain
  # the wheelhouse pins must satisfy the resolver before ANY install
  step_wheelhouse
  "$PY" -m pip install -q "$WHEELHOUSE"/*.whl >/dev/null 2>&1 || true
  if [ "$base_ok" = 0 ]; then
    if ! "$PY" -m pip install -q -e ".[dev]" 2>/tmp/.uape-pip-step2.log; then
      if grep -qiE "cairo|pycairo" /tmp/.uape-pip-step2.log; then
        log "pycairo build failed — running the cairo chain (step 4) and retrying"
        step_cairo_chain
        "$PY" -m pip install -q -e ".[dev]" || die "step 2: pip install -e '.[dev]' failed after cairo rescue"
      else
        cat /tmp/.uape-pip-step2.log >&2
        die "step 2: pip install -e '.[dev]' failed"
      fi
    fi
    built "2 project+dev install"
  fi
  if [ "$plugins_ok" = 0 ]; then
    "$PY" -m pip install -q -e ".[circuits,chem,arena-geometry,arena-optimization]" \
      || die "step 2b: plugin extras install failed"
    built "2b plugin extras (circuits,chem,arena-geometry,arena-optimization)"
  fi
}

step_studio() {
  if "$PY" -c "import nicegui" >/dev/null 2>&1; then
    skipped "3 studio extra (nicegui present)"
    return 0
  fi
  "$PY" -m pip install -q -e ".[studio]" || die "step 3: pip install -e '.[studio]' failed"
  "$PY" -c "import studio_app" || die "step 3: studio_app does not import"
  built "3 studio extra (nicegui)"
}

# --------------------------------------------------------------------------
# step 5 — typst vendor integrity + provisioning
# --------------------------------------------------------------------------
step_typst() {
  local have_vendor=0
  if "$PY" scripts/provision_typst_packages.py verify >/dev/null 2>&1; then
    have_vendor=1
  fi
  if [ "$have_vendor" = 0 ]; then
    message "typst vendor snapshot missing or corrupt — restoring"
    mkdir -p vendor_typst_packages
    # Offline-first: the git-tracked vendored_packages/ tree is a full copy.
    if [ -d vendored_packages/preview ]; then
      ( cd vendored_packages/preview && find . -type f | while read -r f; do
          [ -f "$REPO/vendor_typst_packages/preview/$f" ] || {
            mkdir -p "$REPO/vendor_typst_packages/preview/$(dirname "$f")"
            cp "$REPO/vendored_packages/preview/$f" "$REPO/vendor_typst_packages/preview/$f"
          }
        done )
    fi
    # Manifest: regenerate only if absent (the record is deterministic).
    [ -f vendor_typst_packages/VENDOR-RECORD.json ] \
      || "$PY" scripts/provision_typst_packages.py record >/dev/null
    # Network fallback (api.github.com, pinned registry commit) for anything
    # still missing.  Blocked network -> skip-with-message and continue.
    if ! "$PY" scripts/provision_typst_packages.py verify >/dev/null 2>&1; then
      "$PY" - "$REPO" <<'PYEOF' || message "typst restore via typst/packages API failed (network blocked?)"
import json, pathlib, subprocess, sys
repo = pathlib.Path(sys.argv[1])
rec_path = repo / "vendor_typst_packages/VENDOR-RECORD.json"
if not rec_path.is_file():
    sys.exit("no VENDOR-RECORD.json — cannot enumerate files")
rec = json.loads(rec_path.read_text())
commit = rec.get("registry_commit", "fad4d9917ceb94e5633fd6e0816c8159b760d31b")
missing = 0
for pkg in rec["packages"]:
    base = f"packages/preview/{pkg['name']}/{pkg['version']}"
    for rel in pkg["files"]:
        dst = repo / "vendor_typst_packages/preview" / pkg["name"] / pkg["version"] / rel
        if dst.is_file():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://api.github.com/repos/typst/packages/contents/{base}/{rel}?ref={commit}"
        out = subprocess.run(["gh", "api", url, "-H", "Accept: application/vnd.github.raw"],
                             capture_output=True)
        if out.returncode != 0:
            print(f"[bootstrap] still missing: {pkg['name']}/{pkg['version']}/{rel}")
            missing += 1
            continue
        dst.write_bytes(out.stdout)
if missing:
    sys.exit(f"{missing} files unrestorable")
print("[bootstrap] typst vendor files restored from typst/packages")
PYEOF
    fi
    "$PY" scripts/provision_typst_packages.py verify >/dev/null \
      || die "step 5: typst vendor verification failed after restore"
    "$PY" scripts/provision_typst_packages.py provision >/dev/null
    built "5 typst vendor (restored + provisioned)"
    return 0
  fi
  # verify OK — provision only when a runtime target is incomplete
  local need=0 t
  for t in "vendored_packages/preview" "$HOME/.cache/typst/packages/preview"; do
    [ -d "$REPO/$t" ] || [ -d "$t" ] || need=1
  done
  if [ "$need" = 1 ]; then
    "$PY" scripts/provision_typst_packages.py provision >/dev/null
    built "5 typst vendor (provisioned targets)"
  else
    skipped "5 typst vendor (verified; targets present)"
  fi
}

# --------------------------------------------------------------------------
# step 7 — bubblewrap (only when missing)
# --------------------------------------------------------------------------
step_bwrap() {
  if command -v bwrap >/dev/null 2>&1 || [ -x "$PREFIX/bin/bwrap" ]; then
    skipped "7 bwrap (present)"
    return 0
  fi
  command -v gcc >/dev/null || die "step 7: gcc required to build bwrap + libcap shim"
  pip_tools_ok || "$PY" -m pip install -q meson ninja build wheel
  fetch_sources bwrap.tgz
  command -v pkg-config >/dev/null || build_pkgconf
  mkdir -p "$PREFIX/include/sys" "$PREFIX/lib/pkgconfig"
  export PATH="$PREFIX/bin:$PATH"
  export PKG_CONFIG_PATH="$PREFIX/lib/pkgconfig"

  # libcap shim: bubblewrap links capget/capset/cap_from_name only.
  cat > "$PREFIX/include/sys/capability.h" <<'EOF'
/* bootstrap shim for libcap's <sys/capability.h> — bubblewrap 0.9.0 uses
   capget(), capset() and cap_from_name() only. */
#ifndef _SYS_CAPABILITY_H_
#define _SYS_CAPABILITY_H_
#include <linux/capability.h>
#include <sys/syscall.h>
#include <unistd.h>
typedef int cap_value_t;
int capget(cap_user_header_t header, cap_user_data_t data);
int capset(cap_user_header_t header, cap_user_data_t data);
int cap_from_name(const char *name, cap_value_t *cap_p);
#ifndef CAP_TO_INDEX
#define CAP_TO_INDEX(x) ((x) >> 5)
#endif
#ifndef CAP_TO_MASK
#define CAP_TO_MASK(x) (1U << ((x) & 31))
#endif
#endif
EOF
  cat > "$SRC/libcap-shim.c" <<'EOF'
#include <sys/syscall.h>
#include <unistd.h>
#include <string.h>
#include <errno.h>
typedef int cap_value_t;
int capget(void *h, void *d) { return (int)syscall(SYS_capget, h, d); }
int capset(void *h, void *d) { return (int)syscall(SYS_capset, h, d); }
static const char *const names[] = {
  "chown","dac_override","dac_read_search","fowner","fsetid","kill","setgid",
  "setuid","setpcap","linux_immutable","net_bind_service","net_broadcast",
  "net_admin","net_raw","ipc_lock","ipc_owner","sys_module","sys_rawio",
  "sys_chroot","sys_ptrace","sys_pacct","sys_admin","sys_boot","sys_nice",
  "sys_resource","sys_time","sys_tty_config","mknod","lease","audit_write",
  "audit_control","setfcap","mac_override","mac_admin","syslog","wake_alarm",
  "block_suspend","audit_read","perfmon","bpf","checkpoint_restore" };
int cap_from_name(const char *name, cap_value_t *cap_p) {
  if (!name || !cap_p) { errno = EINVAL; return -1; }
  if (strncmp(name, "cap_", 4) != 0) { errno = EINVAL; return -1; }
  for (int i = 0; i < (int)(sizeof(names) / sizeof(names[0])); i++) {
    if (strcmp(name + 4, names[i]) == 0) { *cap_p = i; return 0; }
  }
  errno = EINVAL; return -1;
}
EOF
  gcc -shared -fPIC -o "$PREFIX/lib/libcap.so" "$SRC/libcap-shim.c"
  cat > "$PREFIX/lib/pkgconfig/libcap.pc" <<EOF
prefix=$PREFIX
Name: libcap
Description: bootstrap shim (capget/capset/cap_from_name)
Version: 2.69
Cflags: -I$PREFIX/include
Libs: -L$PREFIX/lib -lcap
EOF

  extract_into "$SRC/bwrap.tgz"
  ( cd "$SRC/$(top_dir "$SRC/bwrap.tgz")" \
    && meson setup build --prefix="$PREFIX" \
         -Dbash_completion=disabled -Dzsh_completion=disabled -Dman=disabled -Dtests=false >/dev/null \
    && ninja -C build >/dev/null && ninja -C build install >/dev/null )
  [ -x "$PREFIX/bin/bwrap" ] || die "step 7: bwrap build produced no binary"
  built "7 bwrap 0.9.0 + libcap shim"
}

# --------------------------------------------------------------------------
# step 8 — environment file + summary
# --------------------------------------------------------------------------
write_envfile() {
  mkdir -p "$(dirname "$ENVFILE")"
  {
    echo "# generated by scripts/bootstrap_studio.sh — source before tests/launcher"
    echo "export PATH=\"$VENV/bin:$PREFIX/bin:\$PATH\""
    echo "export LD_LIBRARY_PATH=\"$PREFIX/lib/x86_64-linux-gnu:$PREFIX/lib\${LD_LIBRARY_PATH:+:\$LD_LIBRARY_PATH}\""
    echo "export PKG_CONFIG_PATH=\"$PREFIX/lib/pkgconfig\""
    echo "export PKG_CONFIG_ALLOW_SYSTEM_CFLAGS=1"
    echo "export PYTHONPATH=\"$REPO/src:$REPO:.\""
  } > "$ENVFILE"
}

summary() {
  write_envfile
  echo
  echo "== bootstrap summary =="
  echo "built:"
  if [ ${#BUILT[@]} -eq 0 ]; then echo "  (none — tree already healthy)"; else printf '  - %s\n' "${BUILT[@]}"; fi
  echo "skipped:"
  printf '  - %s\n' "${SKIPPED[@]:-(none)}"
  if [ ${#MESSAGES[@]} -gt 0 ]; then
    echo "notes:"
    printf '  - %s\n' "${MESSAGES[@]}"
  fi
  echo "next:"
  echo "  scripts/run_studio.sh                 # -> http://localhost:8080"
  echo "  . $ENVFILE && .venv/bin/python -m pytest -q   # -> all tests pass"
}

# --------------------------------------------------------------------------
main() {
  log "repo: $REPO"
  step_venv
  pip_tools_ok || "$PY" -m pip install -q meson ninja build wheel
  step_project      # wheelhouse first, then installs; rescued by step_cairo_chain
  step_studio
  step_typst
  step_wheelhouse
  step_bwrap
  summary
}

main "$@"
