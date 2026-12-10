#!/usr/bin/env python3
"""Drive the EasyEDA Pro CLI for the fra-10m project (regeneration pipeline).

    python3 scripts/eeda.py open       # hidden editor + open the project; prints the session id
    export EASYEDA_SESSION=<session id with the fra-10m project open>
    python3 scripts/eeda.py sch        # generate + build schematic, ERC, export, netlist compare
    python3 scripts/eeda.py sch-check  # ERC / export / compare only (no rebuild)
    python3 scripts/eeda.py pcb        # PCB: probe/import, place (gen_pcb.py), board features,
                                       #      silk, autoroute, pours, DRC, save (js/05..09),
                                       #      then pcb-silk
    python3 scripts/eeda.py pcb-silk   # PCB: designators / labels placed again clear of every via
                                       #      on the routed board (gen_pcb.py --silk, js/13), DRC,
                                       #      save, silkscreen check (check_pcb.py silk)
    python3 scripts/eeda.py pcb-finish # PCB: pours + DRC + save only
    python3 scripts/eeda.py pcb-repair # PCB: rip up DRC-flagged copper, re-route, pour, DRC
    python3 scripts/eeda.py outputs    # fabrication + documentation exports, then the netlist
                                       #      rebuilt from the Gerber (check_pcb.py copper)
    python3 scripts/eeda.py check      # check_pcb.py silk + copper on the last build / export
    python3 scripts/eeda.py 3d         # only the three 3D PNG views (part of outputs)
    python3 scripts/eeda.py sync       # mirror project + exports into hardware/ (easyeda/, exports/)

Environment:
  EASYEDA_CLI      CLI executable (default: macOS app bundle path)
  EASYEDA_SESSION  session id (from `eeda.py open`; do not use `EasyEDA-Pro open --path`,
                   see js/00_open_project.js)
  EASYEDA_PROJECT  project folder (default ~/Documents/EasyEDA-Pro/projects/fra-10m)

No ordering API is ever called by these scripts (no PCB_ManufactureData.place*Order,
no SCH_ManufactureData.place*Order).
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
BUILD = ROOT / "build"
CLI = os.environ.get("EASYEDA_CLI", "/Applications/EasyEDA-Pro.app/Contents/MacOS/EasyEDA-Pro")
PROJECT = Path(os.environ.get("EASYEDA_PROJECT", Path.home() / "Documents/EasyEDA-Pro/projects/fra-10m"))
EXPORT = PROJECT / "export"
TITLE = {"Company": "FRA-poc", "Version": "rev0.1", "Drawn": "easyeda/scripts (generated)"}
FORBIDDEN = ("placeComponentsOrder", "placeSmtComponentsOrder", "placePcbOrder", "placeSmtOrder", "Order(")


def invoke(code_file: Path, args: dict | None = None, timeout_ms: int = 1_800_000, ext: bool = False) -> dict:
    src = code_file.read_text()
    bad = [f for f in FORBIDDEN if f in src]
    if bad:
        raise SystemExit(f"refusing to run {code_file.name}: contains ordering call {bad}")
    session = os.environ.get("EASYEDA_SESSION")
    if not session:
        raise SystemExit("set EASYEDA_SESSION")
    cmd = [CLI, "invoke", "--session", session, "--timeout", str(timeout_ms), "--code-file", str(code_file)]
    if args is not None:
        cmd += ["--args", json.dumps(args)]
    if ext:
        cmd += ["--ext-uuid", "eda"]
    res = subprocess.run(cmd, capture_output=True, text=True)
    try:
        env = json.loads(res.stdout)
    except json.JSONDecodeError:
        raise SystemExit(f"{code_file.name}: no JSON from CLI: {res.stdout[:500]} {res.stderr[:500]}")
    if not env.get("ok"):
        raise SystemExit(f"{code_file.name}: {env.get('error')}")
    return env["value"]


def open_session() -> int:
    """Start a hidden bare editor and open the project in it by uuid (see js/00_open_project.js)."""
    res = subprocess.run([CLI, "open", "--headless", "true"], capture_output=True, text=True)
    try:
        session = json.loads(res.stdout)["value"]["sessionId"]
    except (ValueError, KeyError, TypeError):
        raise SystemExit(f"open: {res.stdout[:300]} {res.stderr[:300]}")
    os.environ["EASYEDA_SESSION"] = session
    uuid = hashlib.sha256(str(PROJECT).rstrip("/").encode()).hexdigest()   # local project uuid = sha256(path)
    v = invoke(SCRIPTS / "js" / "00_open_project.js", {"uuid": uuid}, timeout_ms=180_000)
    print("project:", v["name"], v["uuid"], v["schematics"])
    print(f"export EASYEDA_SESSION={session}")
    print(f"close later with: {CLI} session close {session} --destroy")
    return 0


def run_py(script: str, *argv: str) -> int:
    return subprocess.run([sys.executable, str(SCRIPTS / script), *argv]).returncode


def sch(build: bool = True) -> int:
    if build:
        if run_py("gen_schematic.py"):
            return 1
        v = invoke(BUILD / "03_build_schematic.gen.js")
        print("build:", v["stats"])
        for line in v.get("log") or []:
            print("  ", line)
    pages = json.loads((BUILD / "sch_pages.json").read_text())
    EXPORT.mkdir(parents=True, exist_ok=True)
    check_args = {"outDir": str(EXPORT) + "/", "export": True, "titleBlock": TITLE, "pageSizes": pages["pageSizes"]}
    v = invoke(SCRIPTS / "js" / "04_check_schematic.js", check_args, ext=True)
    drc = v.get("drc") or []
    if drc and all(e["rule"] == "INCONPARTATTR" for e in drc):
        # first canvas load of a multi-part symbol placed through the Source API reports
        # its parts as inconsistent although the stored attributes are identical; the
        # check is clean once the pages have been opened, so run it once more
        print("ERC first pass:", [(e['type'], e['rule']) for e in drc], "-> re-check")
        v = invoke(SCRIPTS / "js" / "04_check_schematic.js", check_args, ext=True)
        drc = v.get("drc") or []
    (BUILD / "erc.json").write_text(json.dumps(v | {"drc": drc}, indent=1, ensure_ascii=False))
    print("pages:", [(p["name"], p["size"]) for p in v["pages"]])
    print("files:", v.get("files"))
    print(f"ERC: {len(drc)} items", [(e['type'], e['rule']) for e in drc][:20])
    rc = run_py("compare_netlist.py", str(EXPORT / "fra-10m_netlist.enet"), str(ROOT / "docs" / "netlist_check.md"))
    return 1 if (rc or any(e["type"] in ("error", "fatalError") for e in drc)) else 0


def route_pcb(cfg: dict, limit_s: int = 2400) -> int:
    """Start the fast-engine autorouter and poll it to completion (geometry is committed only then)."""
    v = invoke(SCRIPTS / "js" / "07_route_pcb.js", {"engineConfig": cfg}, timeout_ms=120_000)
    job = v["job"]["jobId"]
    (BUILD / "route_job.txt").write_text(job + "\n")      # lets a second shell query / cancel the job
    print(f"  route job {job}", flush=True)
    t0 = time.time()
    while True:
        time.sleep(15)
        s = invoke(SCRIPTS / "js" / "08_job_status.js", {"jobId": job, "logTail": 3}, timeout_ms=60_000)
        st = s["status"] or {}
        print(f"  route {int(time.time() - t0):4d}s {st.get('state')} {st.get('progress')}%", flush=True)
        if st.get("state") in ("completed", "failed", "canceled") or time.time() - t0 > limit_s:
            full = invoke(SCRIPTS / "js" / "08_job_status.js", {"jobId": job, "logTail": 5000}, timeout_ms=60_000)
            (BUILD / "route_log.json").write_text(json.dumps(full, indent=1, ensure_ascii=False))
            for line in full.get("log") or []:
                try:
                    msg = json.loads(line).get("message", "")
                except (ValueError, AttributeError):
                    msg = str(line)
                if any(k in msg for k in ("open", "converged", "early stop", "segs ", "已写回", "sealed", "error")):
                    print("  |", msg[:300])
            if st.get("state") == "completed":
                return 0
            if st.get("state") not in ("failed", "canceled"):   # time limit: stop the job so it cannot write back later
                (BUILD / "cancel_job.js").write_text(
                    "return await eda.pcb_Document.cancelAutoJob(__CLI__.args.jobId);\n")
                c = invoke(BUILD / "cancel_job.js", {"jobId": job}, timeout_ms=60_000)
                print("  route time limit: job canceled", c, flush=True)
            print("route:", st)
            return 1


def pcb(route: bool = True) -> int:
    """Probe / import, place (gen_pcb.py), build board features, autoroute, pour, DRC, save."""
    sys.path.insert(0, str(SCRIPTS))
    import design  # noqa: PLC0415

    v = invoke(SCRIPTS / "js" / "05_probe_pcb.js", {"expected": len(design.COMPS)}, timeout_ms=600_000)
    bad = pad_net_diff(v, design)
    if bad:
        # e.g. pads that picked up the net of a stale track: a forced import restores the schematic nets
        print("PCB pad nets differ from design.py, re-importing:", bad[:10])
        v = invoke(SCRIPTS / "js" / "05_probe_pcb.js", {"expected": len(design.COMPS), "forceImport": True},
                   timeout_ms=600_000)
        bad = pad_net_diff(v, design)
        if bad:
            print("PCB pad nets still differ from design.py:", bad[:20])
            return 1
    BUILD.mkdir(exist_ok=True)
    (BUILD / "pcb_geom.json").write_text(json.dumps(v))
    print("probe:", v["pcb"], "imported" if v.get("imported") else "", len(v["comps"]), "components")
    if run_py("gen_pcb.py"):
        return 1
    v = invoke(BUILD / "06_build_pcb.gen.js", timeout_ms=900_000)
    (BUILD / "pcb_build.json").write_text(json.dumps(v, indent=1))
    print("build:", {k: v.get(k) for k in ("placement", "model3D", "preroutes", "outline", "band", "keepouts", "pours", "holes",
                                          "testPads", "designators", "texts", "saved")})
    silk_rc = run_py("check_pcb.py", "silk")     # designators / labels as EasyEDA drew them
    plan = json.loads((BUILD / "pcb_plan.json").read_text())
    if not route:
        return pcb_finish(plan) or silk_rc
    if route_pcb(plan["route"]):
        return 1
    rc = pcb_finish(plan)
    rc = repair_loop(plan) if rc else rc
    # the silkscreen was placed before routing, when only the hand-placed vias were known
    return rc or pcb_silk()


def pcb_silk() -> int:
    """Designators / labels placed again clear of every via on the routed board: the vias are read
    from the board, gen_pcb.py --silk places the texts again, js/13_silk_pcb.js moves them, runs the
    DRC and saves; then check_pcb.py silk checks the text boxes EasyEDA drew against the vias too."""
    v = invoke(SCRIPTS / "js" / "13_silk_pcb.js", {}, timeout_ms=300_000)
    BUILD.mkdir(exist_ok=True)
    (BUILD / "board_vias.json").write_text(json.dumps({"vias": v["vias"]}))
    if run_py("gen_pcb.py", "--silk", str(BUILD / "board_vias.json")):
        return 1
    plan = json.loads((BUILD / "pcb_plan.json").read_text())
    args = {"apply": True, **{k: plan[k] for k in ("designators", "hiddenDesignators", "texts")}}
    w = invoke(SCRIPTS / "js" / "13_silk_pcb.js", args, timeout_ms=900_000)
    build = json.loads((BUILD / "pcb_build.json").read_text())
    build["silk"] = w["silk"]          # the text boxes check_pcb.py silk reads
    (BUILD / "pcb_build.json").write_text(json.dumps(build, indent=1))
    (BUILD / "drc_silk.json").write_text(json.dumps(w["drc"], indent=1, ensure_ascii=False))
    s, d = w["silk"], w["drc"]
    print(f"silk moved: {len(s['designators'])} designators, {len(s['texts'])} labels "
          f"({w['labelsRemoved']} old labels removed), hidden {s['hidden']}, missing {s['missing']}; saved: {w['saved']}")
    print(f"DRC: {d['state']} total={d.get('totalCount')} failedRules={d.get('failedItems')}")
    for k, n in sorted(d.get("byRule", {}).items(), key=lambda kv: -kv[1]):
        print(f"  {n:5d}  {k}")
    rc = run_py("check_pcb.py", "silk")
    return 1 if (rc or s["missing"] or d["state"] != "passed" or not w["saved"]) else 0


def pad_net_diff(probe: dict, design) -> list:
    """(designator, pad, design.py net, PCB net) for every pad whose net differs."""
    pcb = {(c["des"], str(p["n"])): p.get("net") or "" for c in probe["comps"] for p in c["pads"]}
    dsn = {(c.ref, str(n)): net or "" for c in design.COMPS for n, net in c.pins.items()}
    return [(*k, dsn.get(k), pcb.get(k)) for k in sorted(set(pcb) | set(dsn)) if dsn.get(k, "") != pcb.get(k, "")]


def repair_loop(plan: dict, rounds: int = 4) -> int:
    """Rip up the tracks / vias the DRC flags and let the router redo only those (keep the rest)."""
    for i in range(rounds):
        r = invoke(SCRIPTS / "js" / "11_repair_pcb.js", timeout_ms=900_000)
        print(f"repair {i + 1}: {r['violations']} violations -> removed {r['lines']} tracks, {r['vias']} vias "
              f"on {len(r['nets'])} nets")
        if r.get("lockedFlagged"):
            print("  hand-routed tracks / vias in violations (kept, fix gen_pcb.py):", sorted(set(r["lockedFlagged"])))
        cfg = dict(plan["route"], keepExisting=True)
        if route_pcb(cfg):
            # the fast engine's local re-arrangement step can crash on kept copper: retry without it
            if route_pcb(dict(cfg, clusterTries=0, cluster=[])):
                return 1
        if pcb_finish(plan) == 0:
            return 0
    return 1


def pcb_finish(plan: dict | None = None) -> int:
    plan = plan or json.loads((BUILD / "pcb_plan.json").read_text())
    v = invoke(SCRIPTS / "js" / "09_finish_pcb.js", {"pours": plan["pours"], "smdPads": plan.get("smdPads", [])},
               timeout_ms=900_000)
    (BUILD / "drc.json").write_text(json.dumps(v, indent=1, ensure_ascii=False))
    d = v["drc"]
    if v.get("inPadVias"):
        print("  router vias inside SMD pads, deleted:", [(w["net"], w["x"], w["y"]) for w in v["inPadVias"]])
    print("copper:", v["copper"], "pours:", len(v["pours"]), "saved:", v["saved"])
    print(f"DRC: {d['state']} total={d.get('totalCount')} failedRules={d.get('failedItems')}")
    for k, n in sorted(d.get("byRule", {}).items(), key=lambda kv: -kv[1]):
        print(f"  {n:5d}  {k}")
    return 0 if d["state"] == "passed" else 1


def outputs() -> int:
    """Fabrication + documentation exports into the project export folder (getters only, no order API)."""
    EXPORT.mkdir(parents=True, exist_ok=True)
    v = invoke(SCRIPTS / "js" / "10_pcb_outputs.js", {"outDir": str(EXPORT) + "/", "name": "fra-10m"},
               timeout_ms=900_000, ext=True)
    for f in v["files"]:
        print(f"  {f['what']:<11} {f['name']:<28} {f.get('bytes', 0):>10} bytes  saved={f.get('ok')}")
    for line in v["log"]:
        print("  note:", line)
    if len(v["files"]) < 7:
        return 1
    rc = check_copper(EXPORT / "fra-10m_gerber.zip")   # the archive just exported; the 3D views are
                                                         # rendered even when the copper check fails
    return pcb_3d() or rc


def check_copper(gerber: Path | None = None) -> int:
    """Netlist rebuilt from the exported Gerber (shorts / opens / isolation band / sensitive nets).
    With a path, that archive and nothing else is checked; without, check_pcb.py looks in this
    project's export folder (EASYEDA_PROJECT), then hardware/exports/."""
    if not shutil.which("uv"):
        print("check_pcb copper skipped: needs uv (shapely + gerbonara)")
        return 1
    extra = ["--gerber", str(gerber)] if gerber else []
    return subprocess.run(["uv", "run", "-q", "--with", "shapely", "--with", "gerbonara", "python3",
                           str(SCRIPTS / "check_pcb.py"), "copper", *extra]).returncode


def pcb_3d() -> int:
    """Top / front / corner PNG views from the 3D preview into the export folder."""
    c, z = 1968.5, 31.5   # board centre (mil) and top surface
    # The zoom must be given: without "scale" the views inherit whatever zoom the preview opened
    # with (0.162 in a fresh 4.1.126 session), which cut the board edges off.  0.12 shows the whole
    # 100 x 100 mm board with a margin in all three views.  This is for a devicePixelRatio of 1:
    # 12_pcb_3d_images.js multiplies it by the screen's ratio (a Retina screen halved the board).
    scale = 0.12
    views = [
        {"tag": "top", "position": {"x": c, "y": c, "z": 9000}, "target": {"x": c, "y": c, "z": z},
         "up": {"x": 0, "y": 1, "z": 0}, "isOrth": True, "scale": scale},
        {"tag": "front", "position": {"x": c, "y": -5944, "z": 7944}, "target": {"x": c, "y": c, "z": z},
         "up": {"x": 0, "y": 0.7071, "z": 0.7071}, "isOrth": False, "scale": scale},
        {"tag": "corner", "position": {"x": -3200, "y": -3600, "z": 5200}, "target": {"x": c, "y": c, "z": z},
         "up": {"x": 0, "y": 0, "z": 1}, "isOrth": False, "scale": scale},
    ]
    EXPORT.mkdir(parents=True, exist_ok=True)
    w = invoke(SCRIPTS / "js" / "12_pcb_3d_images.js", {"outDir": str(EXPORT) + "/", "name": "fra-10m",
                                                        "views": views}, timeout_ms=300_000, ext=True)
    for f in w["files"]:
        print(f"  {f['what']:<11} {f['name']:<28} {f.get('bytes', 0):>10} bytes  saved={f.get('ok')}")
    for line in w["log"]:
        print("  note:", line)
    return 0 if len(w["files"]) == len(views) else 1


def sync() -> int:
    """Mirror the EasyEDA project folder and the exports into the repository (layout of spec section 14):
    hardware/easyeda/ (editable project), hardware/exports/ (every export), and the canonical copies
    hardware/schematic.pdf, hardware/netlist.enet, hardware/manufacturing/gerber.zip."""
    dst = ROOT / "hardware" / "easyeda"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(PROJECT, dst, ignore=shutil.ignore_patterns("export", ".DS_Store", "*.bak"))
    out = ROOT / "hardware" / "exports"
    out.mkdir(parents=True, exist_ok=True)
    skipped = []
    if EXPORT.exists():
        for f in sorted(EXPORT.iterdir()):
            if not f.is_file() or f.name.startswith("probe_"):
                continue
            if f.name.endswith("_ibom.html"):
                skipped.append(f.name)      # ~140 MB: over GitHub's 100 MB file limit; regenerate with `outputs`
            elif f.suffix == ".step":
                with zipfile.ZipFile(out / (f.stem + "_step.zip"), "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
                    z.write(f, f.name)      # 95 MB STEP -> ~18 MB
            else:
                shutil.copy2(f, out / f.name)
    canon = {"fra-10m_schematic.pdf": ROOT / "hardware" / "schematic.pdf",
             "fra-10m_netlist.enet": ROOT / "hardware" / "netlist.enet",
             "fra-10m_gerber.zip": ROOT / "hardware" / "manufacturing" / "gerber.zip",
             "fra-10m_pcb.pdf": ROOT / "hardware" / "manufacturing" / "assembly_drawing.pdf"}
    for name, target in canon.items():
        if (out / name).exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(out / name, target)
    print(f"synced {PROJECT} -> {dst}, exports -> {out}" + (f" (not copied: {', '.join(skipped)})" if skipped else ""))
    return 0


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "open":
        return open_session()
    if cmd == "sch":
        return sch(True)
    if cmd == "sch-check":
        return sch(False)
    if cmd == "pcb":
        return pcb(True)
    if cmd == "pcb-noroute":
        return pcb(False)
    if cmd == "pcb-finish":
        return pcb_finish()
    if cmd == "pcb-silk":
        return pcb_silk()
    if cmd == "pcb-repair":
        return repair_loop(json.loads((BUILD / "pcb_plan.json").read_text()))
    if cmd == "3d":
        return pcb_3d()
    if cmd == "check":
        return run_py("check_pcb.py", "silk") or check_copper()
    if cmd == "outputs":
        return outputs()
    if cmd == "sync":
        return sync()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
