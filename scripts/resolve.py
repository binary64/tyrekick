#!/usr/bin/env python3
"""Work out which libraries an AppImage expects the host to provide but a stock
desktop does not have, and how to install them on each distro.

This is the engine of the `deps` check (checks/deps.py), run step by step by
.github/workflows/check-deps.yml: a clean VM that never executes the AppImage. Its only
input from the sandbox is the output of the `static` and `runtime_libs` checks, treated as
untrusted data (every soname is validated before it reaches a command line or a lookup).

  resolve.py ubuntu <static.json> <work>   stock Ubuntu 24.04 desktop + apt
                                           (env SOURCE_URL names the AppImage file)
  resolve.py nix    <work>                 nixpkgs attrs + appimage-run's environment
  resolve.py others <work>                 Fedora (dnf) and Arch (pacman), via containers
  resolve.py finish <work> <deps.json>     assemble the structured remedies

Output (deps.json):
  missing:  [{soname, needed_by, appimage_excludelist, providers: {ubuntu-24.04, nix, fedora, arch}}]
  remedies: [{id, label, packages, command, snippet?, snippet_lang?, notes, checked}]
  optional_at_runtime: {libraries: [{soname, appimage_excludelist, providers}], remedies: [...]}
                       libraries the app dlopen()ed without success (checks/runtime_libs.py)
"""
import gzip
import json
import os
import re
import subprocess
import sys
import urllib.request

SONAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.+-]{0,100}\.so(\.[0-9A-Za-z_]+)*$")
PKG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.+-]{0,100}$")
FILE = re.compile(r"[^A-Za-z0-9._+-]")
UBUNTU = "http://archive.ubuntu.com/ubuntu/dists"
LIBDIRS = {"usr/lib/x86_64-linux-gnu", "lib/x86_64-linux-gnu", "usr/lib64", "lib64", "usr/lib", "lib"}
OTHERS = [("fedora", "Fedora (dnf)", "sudo dnf install"),
          ("arch", "Arch, Manjaro (pacman)", "sudo pacman -S --needed")]
EXCLUDELIST = "https://raw.githubusercontent.com/AppImageCommunity/pkg2appimage/master/excludelist"


def load(work):
    with open(os.path.join(work, "state.json"), encoding="utf-8") as f:
        return json.load(f)


def save(work, state):
    with open(os.path.join(work, "state.json"), "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def fetch(url, dest=None):
    if dest and os.path.exists(dest):
        return dest
    with urllib.request.urlopen(url, timeout=120) as r:
        data = r.read()
    if dest:
        with open(dest, "wb") as f:
            f.write(data)
        return dest
    return data.decode("utf-8", "replace")


def output(**kv):
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            for k, v in kv.items():
                f.write(f"{k}={v}\n")
    print(kv)


def run(cmd, timeout=600):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def nix_expr(attrs):
    """appimage-run with extra libraries in its environment."""
    return ("(builtins.getFlake \"nixpkgs\").legacyPackages.${builtins.currentSystem}"
            f".appimage-run.override {{ extraPkgs = p: [ {' '.join('p.' + a for a in attrs)} ]; }}")


def runtime_misses(static_path, linked):
    """Sonames from the runtime_libs check, next to static.json. Linked ones are covered already."""
    path = os.path.join(os.path.dirname(static_path), "runtime_libs.json")
    if not os.path.exists(path) or os.path.getsize(path) > 1024 * 1024:
        return []
    with open(path, encoding="utf-8") as f:
        found = (json.load(f).get("data") or {}).get("not_found") or []
    names = {x.get("soname") for x in found[:100] if isinstance(x, dict)}
    return sorted(so for so in names if isinstance(so, str) and SONAME.match(so) and so not in linked)


# ------------------------------------------------------------------ ubuntu
def phase_ubuntu(static_path, work):
    os.makedirs(work, exist_ok=True)
    if os.path.getsize(static_path) > 1024 * 1024:
        sys.exit("static.json too large")
    with open(static_path, encoding="utf-8") as f:
        static = json.load(f)
    raw = (static.get("data") or {}).get("needed_unbundled") or {}
    needs = {}
    for so, by in list(raw.items())[:300]:
        if isinstance(so, str) and SONAME.match(so):
            needs[so] = [str(b)[:200] for b in (by or [])[:5]]
    runtime = runtime_misses(static_path, needs)
    src = os.environ.get("SOURCE_URL") or ""
    appfile = FILE.sub("", src.rsplit("/", 1)[-1])[:120] or "app.AppImage"

    # The package list of a default Ubuntu 24.04 desktop install (newest point release).
    idx = fetch("https://releases.ubuntu.com/24.04/")
    mans = sorted(set(re.findall(r"ubuntu-24\.04[0-9.]*-desktop-amd64\.manifest", idx)),
                  key=lambda m: [int(x) for x in re.findall(r"\d+", m)])
    manifest_name = mans[-1]
    manifest = {line.split()[0].split(":")[0]
                for line in fetch(f"https://releases.ubuntu.com/24.04/{manifest_name}").splitlines() if line.strip()}

    # Which package ships each soname, from the archive's Contents index.
    cache = os.environ.get("CONTENTS_CACHE", work)
    os.makedirs(cache, exist_ok=True)
    providers = {so: {} for so in [*needs, *runtime]}       # soname -> {pkg: component}
    for suite in ("noble", "noble-updates"):
        path = fetch(f"{UBUNTU}/{suite}/Contents-amd64.gz", os.path.join(cache, f"Contents-{suite}.gz"))
        with gzip.open(path, "rt", encoding="utf-8", errors="replace") as f:
            for line in f:
                fp, _, pkgs = line.rstrip("\n").rpartition(" ")
                fp = fp.strip()
                d, _, base = fp.rpartition("/")
                if base in providers and d in LIBDIRS:
                    for q in pkgs.strip().split(","):
                        parts = q.split("/")
                        comp = parts[0] if len(parts) == 3 else "main"
                        providers[base][parts[-1]] = comp

    excluded = {line.split()[0] for line in fetch(EXCLUDELIST).splitlines()
                if line.strip() and not line.startswith("#")}
    rank = {"main": 0, "restricted": 1, "universe": 2, "multiverse": 3}

    def lookup(so):
        """None if a stock desktop already has it."""
        pk = providers[so]
        if any(p in manifest for p in pk):
            return None
        best = sorted(pk, key=lambda p: (rank.get(pk[p], 9), "-dbg" in p, len(p), p))
        return {"soname": so, "appimage_excludelist": so in excluded, "providers": {"ubuntu-24.04": best[:4]}}

    missing = {so: {**m, "needed_by": by} for so, by in needs.items() if (m := lookup(so))}
    optional = {so: m for so in runtime if (m := lookup(so))}

    state = {"appfile": appfile, "manifest": manifest_name, "all_needs": sorted(needs),
             "missing": missing, "optional": optional}
    save(work, state)
    apt = sorted({m["providers"]["ubuntu-24.04"][0] for m in missing.values() if m["providers"]["ubuntu-24.04"]})
    output(missing=len(missing), lookups=len(missing) + len(optional), apt=" ".join(apt))


# ------------------------------------------------------------------ nix
def phase_nix(work):
    state = load(work)
    rc, out, err = run(["nix", "build", "--no-link", "--print-out-paths",
                        "github:nix-community/nix-index-database#nix-index-with-db"], 900)
    if rc:
        state["nix_error"] = err[-500:]
        save(work, state)
        return
    locate = os.path.join(out.strip().splitlines()[-1], "bin", "nix-locate")
    print("nix-locate at", locate, os.path.exists(locate), flush=True)

    # appimage-run's FHS environment: everything in its runtime closure is on the
    # library path when an AppImage runs under it.
    _, ar, _ = run(["nix", "eval", "--raw", "nixpkgs#appimage-run.outPath"])
    _, clos, _ = run(["nix", "path-info", "-r", "--store", "https://cache.nixos.org", ar.strip()], 300)
    closure = set(clos.split())
    state["nix_closure_size"] = len(closure)
    print("appimage-run", ar.strip(), "closure", len(closure), flush=True)

    attrs, in_env = {}, {}
    for so in [*state["all_needs"], *state["optional"]]:
        rc, o, err = run([locate, "--minimal", "--whole-name", "--at-root", f"/lib/{so}"], 120)
        print(f"nix-locate {so}: rc={rc} {o.split()[:6]} {err.strip()[-200:]}", flush=True)
        cands = sorted({re.sub(r"\.(out|lib)$", "", a) for a in o.split()},
                       key=lambda a: ("." in a, "unwrapped" in a, not a.startswith("lib"), len(a), a))
        cands = [a for a in cands if PKG.match(a)][:6]
        if not cands:
            continue
        attrs[so] = cands
        for a in cands:
            _, paths, _ = run(["nix", "eval", "--json", f"nixpkgs#{a}",
                               "--apply", "p: map (o: p.${o}.outPath) (p.outputs or [\"out\"])"], 120)
            try:
                if closure & set(json.loads(paths)):
                    in_env[so] = a
                    break
            except json.JSONDecodeError:
                continue

    nix_missing = {}
    for so in state["all_needs"]:
        if so in in_env or so not in attrs:
            continue
        nix_missing[so] = attrs[so][0]
    for so, m in [*state["missing"].items(), *state["optional"].items()]:
        m["providers"]["nix"] = [in_env[so]] if so in in_env else attrs.get(so, [])[:4]
    state["optional_nix_extra"] = sorted({attrs[so][0] for so in state["optional"] if so in attrs and so not in in_env})
    state["optional_in_appimage_run"] = {so: in_env.pop(so) for so in state["optional"] if so in in_env}
    state["nix"] = {"in_appimage_run": in_env, "extra": nix_missing,
                    "unknown": sorted(so for so in state["all_needs"] if so not in attrs)}

    extra = sorted(set(nix_missing.values()))
    if extra:
        expr = nix_expr(extra)
        rc, _, err = run(["nix", "eval", "--impure", "--raw", "--expr", f"({expr}).drvPath"], 600)
        state["nix"]["expr"] = expr
        state["nix"]["evaluates"] = rc == 0
        if rc:
            state["nix"]["eval_error"] = err[-400:]
    if state["optional_nix_extra"]:
        both = nix_expr(sorted({*extra, *state["optional_nix_extra"]}))
        rc, _, _ = run(["nix", "eval", "--impure", "--raw", "--expr", f"({both}).drvPath"], 600)
        state["optional_nix_expr"] = both if rc == 0 else None
    save(work, state)


# ------------------------------------------------------------------ fedora / arch
def phase_others(work):
    state = load(work)
    wanted = {**state["missing"], **state["optional"]}
    sos = sorted(wanted)
    if not sos:
        return
    fedora = "; ".join(
        f"echo \"@{so}\"; dnf -q repoquery --whatprovides '{so}()(64bit)' --qf '%{{name}}\\n' 2>/dev/null" for so in sos)
    arch = "pacman -Fy >/dev/null 2>&1; " + "; ".join(
        f"echo \"@{so}\"; pacman -Fq usr/lib/{so} 2>/dev/null" for so in sos)
    for distro, image, script in (("fedora", "fedora:latest", fedora), ("arch", "archlinux:latest", arch)):
        rc, out, err = run(["docker", "run", "--rm", image, "bash", "-c", script], 900)
        cur = None
        found = {}
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("@"):
                cur = line[1:]
                found[cur] = []
            elif cur and line:
                name = line.split("/")[-1]
                if PKG.match(name) and name not in found[cur]:
                    found[cur].append(name)
        for so in sos:
            wanted[so]["providers"][distro] = sorted(found.get(so, []), key=len)[:4]
        state[f"{distro}_image"] = image
    save(work, state)


# ------------------------------------------------------------------ finish
def pick(missing, distro):
    pkgs, unresolved = [], []
    for so, m in sorted(missing.items()):
        c = m["providers"].get(distro) or []
        (pkgs.append(c[0]) if c else unresolved.append(so))
    return sorted(set(pkgs)), unresolved


def optional_section(state):
    """The same per-distro remedies for libraries the app tried to dlopen() and didn't find."""
    libs, app, remedies = state["optional"], state["appfile"], []

    def add(rid, label, pkgs, command, notes, checked):
        remedies.append({"id": rid, "label": label, "packages": pkgs, "command": command,
                         "notes": notes, "checked": checked})

    if libs:
        pk, un = pick(libs, "ubuntu-24.04")
        add("ubuntu-24.04", "Ubuntu 24.04, Mint 22, Pop!_OS (apt)", pk, f"sudo apt install {' '.join(pk)}" if pk else None,
            [f"no Ubuntu package ships {so}" for so in un], "packages resolved from the Ubuntu archive Contents index")
    if libs and "nix" in state:
        in_env, extra, expr = state["optional_in_appimage_run"], state["optional_nix_extra"], state.get("optional_nix_expr")
        add("nix", "Nix, any distro (appimage-run)", extra,
            f"nix shell --impure --expr '{expr}' -c appimage-run ./{app}" if expr else None,
            [f"{so} comes from {a}, already in appimage-run's environment" for so, a in sorted(in_env.items())]
            + [f"no nixpkgs package found for {so}" for so in sorted(libs) if not libs[so]["providers"].get("nix")],
            "the expression evaluates against nixpkgs" if expr else "looked up with nix-locate")
    for distro, label, tool in OTHERS:
        if libs and f"{distro}_image" in state:
            pk, un = pick(libs, distro)
            add(distro, label, pk, f"{tool} {' '.join(pk)}" if pk else None,
                [f"no {distro} package ships {so}" for so in un], f"queried in the {state[distro + '_image']} container")
    return {"libraries": [libs[so] for so in sorted(libs)], "remedies": remedies}


def phase_finish(work, out):
    state = load(work)
    missing, app = state["missing"], state["appfile"]
    remedies = []

    pk, un = pick(missing, "ubuntu-24.04")
    if missing:
        remedies.append({
            "id": "ubuntu-24.04", "label": "Ubuntu 24.04, Mint 22, Pop!_OS (apt)", "packages": pk,
            "command": f"sudo apt install {' '.join(pk)}" if pk else None,
            "notes": [f"no Ubuntu package ships {so}" for so in un],
            "checked": "packages resolved from the Ubuntu archive Contents index; "
                       f"baseline is {state['manifest']}",
        })

    nix = state.get("nix")
    if nix is not None:
        extra = sorted(set(nix["extra"].values()))
        unknown = [so for so in nix["unknown"] if so in missing]
        if not extra:
            cmd, snippet = f"nix run nixpkgs#appimage-run -- ./{app}", None
            checked = (f"{len(nix['in_appimage_run'])} of {len(state['all_needs'])} libraries it links against "
                       f"found in appimage-run's environment (its {state.get('nix_closure_size', '?')}-path closure)")
            if unknown:
                checked = "UNCHECKED for " + ", ".join(unknown) + ": no nixpkgs package found for it. " + checked
        else:
            cmd = f"nix shell --impure --expr '{nix['expr']}' -c appimage-run ./{app}"
            checked = ("the expression evaluates against nixpkgs" if nix.get("evaluates")
                       else "WARNING: the expression did not evaluate: " + nix.get("eval_error", "")[-200:])
            if unknown:
                checked = "no nixpkgs package found for " + ", ".join(unknown) + "; " + checked
        notes = []
        for so, a in sorted(nix["in_appimage_run"].items()):
            if so in missing:
                notes.append(f"{so} comes from {a}, already in appimage-run's environment")
        remedies.append({"id": "nix", "label": "Nix, any distro (appimage-run)",
                         "packages": extra, "command": cmd, "notes": notes, "checked": checked})
        remedies.append({
            "id": "nixos", "label": "NixOS configuration", "packages": extra, "command": None,
            "snippet_lang": "nix",
            "snippet": ("programs.appimage = {\n  enable = true;\n  binfmt = true;\n"
                        + (f"  package = pkgs.appimage-run.override {{\n    extraPkgs = pkgs: [ "
                           f"{' '.join('pkgs.' + a for a in extra)} ];\n  }};\n" if extra else "")
                        + "};"),
            "notes": [f"then run ./{app} directly"], "checked": checked,
        })
        for so in missing:
            missing[so]["providers"].setdefault("nix", [])
    elif "nix_error" in state:
        remedies.append({"id": "nix", "label": "Nix, any distro (appimage-run)", "packages": [],
                         "command": None, "notes": ["Nix lookup failed in CI"], "checked": "failed"})

    for distro, label, tool in OTHERS:
        if missing and f"{distro}_image" in state:
            pk, un = pick(missing, distro)
            remedies.append({"id": distro, "label": label, "packages": pk,
                             "command": f"{tool} {' '.join(pk)}" if pk else None,
                             "notes": [f"no {distro} package ships {so}" for so in un],
                             "checked": f"queried in the {state[distro + '_image']} container"})

    deps = {
        "schema": 2,
        "method": ("readelf DT_NEEDED of every bundled x86-64 ELF, minus what the AppImage ships, "
                   "minus what a stock Ubuntu 24.04 desktop has. Libraries loaded with dlopen() are not in it: "
                   "optional_at_runtime has the ones the app looked for during the run."),
        "baseline": state["manifest"],
        "missing": [missing[so] for so in sorted(missing)],
        "nix_only_missing": sorted(set((nix or {}).get("extra", {})) - set(missing)),
        "remedies": remedies,
        "optional_at_runtime": optional_section(state),
        "nix_check": {k: v for k, v in (nix or {}).items() if k in ("in_appimage_run", "extra", "unknown", "evaluates")},
    }
    with open(out, "w", encoding="utf-8") as f:
        json.dump(deps, f, indent=2)
    print(json.dumps(deps, indent=2))


if __name__ == "__main__":
    phase = sys.argv[1]
    {"ubuntu": lambda: phase_ubuntu(sys.argv[2], sys.argv[3]),
     "nix": lambda: phase_nix(sys.argv[2]),
     "others": lambda: phase_others(sys.argv[2]),
     "finish": lambda: phase_finish(sys.argv[2], sys.argv[3])}[phase]()
