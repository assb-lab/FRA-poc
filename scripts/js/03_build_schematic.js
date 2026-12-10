// 03_build_schematic.js — (re)build the schematic pages of the open project from PLAN.
// PLAN is prepended by scripts/gen_schematic.py (build/03_build_schematic.gen.js).
// Args (optional): {"pages": ["06_TIA"]} rebuilds only those pages.
// Pages named in PLAN are rebuilt; other pages are left alone, except the stock "P1"
// page of a new project and (full rebuild only) generated "NN_NAME" pages that PLAN no longer has.
//
// The pages are drawn in a temporary schematic.  Reason: in EasyEDA Pro 4.1.126,
// modifySchematicPageName() returns false for pages of a schematic that was loaded from disk
// (it only works in a schematic created in the same session), so new pages could not be
// named in place.  It also returns false when another page of the project already has the
// name, so the pages are built as BUILD_<name> and get their real names only after the old
// pages are gone.  Then:
//   * every page rebuilt (the normal case): the old schematic is deleted and the temporary one
//     is bound to the PCB as the new board (a schematic whose last page is deleted is removed
//     by EasyEDA anyway, so the pages cannot simply be swapped);
//   * only some pages rebuilt ({"pages": [...]}): those pages are deleted in the board's
//     schematic and copied in with copySchematicPage (keeps the page name and primitives).
// Schematic / board names are not changed: modifySchematicName() renamed the folder on disk
// without updating the project tree, which is what left the project unusable once.
const args = __CLI__.args || {};
const only = args.pages ? new Set(args.pages) : null;
const projectId = (await eda.dmt_Project.getCurrentProjectInfo()).uuid;
const chk = (r, what) => { if (!r || !r.ok) throw new Error(what + ': ' + JSON.stringify(r && r.error)); return r.value; };
const supply = new Set(PLAN.supply);
const ground = new Set(PLAN.ground);
const DIR = { left: [-1, 0], right: [1, 0], top: [0, 1], bottom: [0, -1] };
const log = [];
const ready = async () => { await eda.dmt_Project.waitForReady(projectId, 30000); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// The names of deleted pages stay taken for a moment after waitForReady(), so renames retry.
// For a few seconds after a schematic or page is deleted, EasyEDA mixes up document ids:
// modifySchematicPageName() then returns false, or true without renaming the page, or renames the
// page's *schematic* instead (that renamed the schematic and then the board to 01_USB_ISO once).
// So every deletion is followed by settle(), and every rename is read back.
const pageName = async (uuid) => {
  for (const s of await eda.dmt_Schematic.getAllSchematicsInfo()) {
    const p = s.page.find((x) => x.uuid === uuid);
    if (p) return p.name;
  }
  return null;
};
const settle = async () => { await ready(); await sleep(5000); await ready(); };
const renamePage = async (uuid, name) => {
  for (let attempt = 0; attempt < 30; attempt++) {
    // the project tree updates asynchronously: an earlier attempt may have worked after all
    if ((await pageName(uuid)) === name) {
      if (attempt) log.push(`rename ${name}: ok after ${attempt} retries`);
      return;
    }
    if (await eda.dmt_Schematic.modifySchematicPageName(uuid, name)) {
      await ready();
      if ((await eda.dmt_Schematic.getAllSchematicsInfo()).some((s) => s.name === name)) {
        throw new Error(`EasyEDA renamed a schematic to ${name} instead of the page; rename it back before rebuilding`);
      }
      if ((await pageName(uuid)) === name) {
        if (attempt) log.push(`rename ${name}: ok after ${attempt} retries`);
        return;
      }
      log.push(`rename ${name}: reported ok but not applied (attempt ${attempt})`);
    }
    await sleep(1000);
    await ready();
  }
  throw new Error('rename failed: ' + name);
};

// The board keeps its PCB when its schematic is deleted (an interrupted run can leave it so):
// then everything is built anew and bound to that PCB.
const boards = await eda.dmt_Board.getAllBoardsInfo();
if (!boards.length) throw new Error('project has no board');
let mainUuid = boards[0].schematic ? boards[0].schematic.uuid : null;
if (!mainUuid && only) throw new Error('the board has no schematic: rebuild every page (no "pages" argument)');
let sch = mainUuid ? await eda.dmt_Schematic.getSchematicInfo(mainUuid) : { uuid: null, name: '(none)', page: [] };
const refresh = async () => { await ready(); sch = await eda.dmt_Schematic.getSchematicInfo(mainUuid); };
const wanted = PLAN.pages.filter((p) => !only || only.has(p.name));
const planNames = new Set(PLAN.pages.map((p) => p.name));

// leftovers of an interrupted run: schematics that are on no board and hold only generated pages
for (const s of await eda.dmt_Schematic.getAllSchematicsInfo()) {
  if (s.uuid === mainUuid || boards.some((b) => b.schematic && b.schematic.uuid === s.uuid)) continue;
  if (s.page.every((p) => planNames.has(p.name) || /^P\d+$/.test(p.name) || /^BUILD\d*_/.test(p.name))) {
    await eda.dmt_Schematic.deleteSchematic(s.uuid);
    log.push('removed leftover schematic ' + s.name);
  }
}

// ---- temporary schematic with the named pages ---------------------------------
const tmpUuid = await eda.dmt_Schematic.createSchematic();
if (!tmpUuid) throw new Error('createSchematic failed');
await ready();
let tmp = await eda.dmt_Schematic.getSchematicInfo(tmpUuid);
const pageUuid = {};
const fresh = [tmp.page[0].uuid];
for (let i = 1; i < wanted.length; i++) {
  const u = await eda.dmt_Schematic.createSchematicPage(tmpUuid);
  if (!u) throw new Error('createSchematicPage failed');
  fresh.push(u);
}
await ready();
// BUILD_ unless a page of the board's schematic still carries that prefix (an interrupted run)
const taken = (await eda.dmt_Schematic.getAllSchematicsInfo()).flatMap((x) => x.page.map((p) => p.name));
let prefix = 'BUILD_';
for (let k = 2; taken.some((n) => n.startsWith(prefix)); k++) prefix = `BUILD${k}_`;
const buildName = (name) => prefix + name;
for (let i = 0; i < wanted.length; i++) {
  await renamePage(fresh[i], buildName(wanted[i].name));
  pageUuid[wanted[i].name] = fresh[i];
}
await ready();
tmp = await eda.dmt_Schematic.getSchematicInfo(tmpUuid);
const tmpName = tmp.name;

// ---- placement ------------------------------------------------------------
const RESERVED = new Set(['Symbol', 'SymbolName', 'Device', 'DeviceName', 'Devices', 'Footprint', 'FootprintName',
  'Footprints', 'Unique ID', 'Designator']);
// the project-library copy of some system devices carries a stale "Name" attribute
// (the MPN instead of "={Value}"), which the ERC reports as ATTRMATCHCODE; use the
// current system-library value
const libNames = new Map();
const libName = async (code) => {
  if (!libNames.has(code)) {
    const d = await eda.lib_Device.getByLcscIds(code);
    libNames.set(code, d && d.otherProperty ? d.otherProperty.Name : undefined);
  }
  return libNames.get(code);
};
const stats = { components: 0, wires: 0, flags: 0, noConnect: 0, sideMismatch: 0, propertyFixes: 0 };
for (const pg of wanted) {
  const id = { projectId, schematicName: tmpName, pageName: buildName(pg.name) };
  const byRef = new Map();
  for (const pl of pg.placements) {
    const opt = { ...id, libraryUuid: pl.libraryUuid, name: pl.name, x: pl.x, y: pl.y, rotation: pl.rotation, designator: pl.ref };
    if (pl.subPartName) opt.subPartName = pl.subPartName;
    const added = chk(await eda.sch_SourcePrimitiveComponent.add(opt), 'add ' + pl.ref);
    if (added.designator !== pl.ref) log.push(`${pl.ref}: designator became ${added.designator}`);
    stats.components++;
    if (!byRef.has(pl.ref)) byRef.set(pl.ref, { pl, ids: [] });
    byRef.get(pl.ref).ids.push(added.primitiveId);
    const geo = chk(await eda.sch_SourcePin.getGeometry({ ...id, primitiveId: added.primitiveId }), 'geometry ' + pl.ref);
    const byNum = new Map(geo.map((g) => [String(g.pinNumber), g]));
    for (const p of pl.pins) {
      const g = byNum.get(String(p.n));
      if (!g) throw new Error(`${pl.ref}: pin ${p.n} not on placed symbol`);
      const px = Math.round(g.x * 100) / 100, py = Math.round(g.y * 100) / 100;
      if (g.side !== p.side) { stats.sideMismatch++; log.push(`${pl.ref}.${p.n}: side ${g.side} (plan ${p.side})`); }
      if (!p.net) {
        chk(await eda.sch_SourcePin.setNoConnect({ ...id, primitiveId: added.primitiveId, pinId: g.pinId, noConnect: true }), 'nc ' + pl.ref);
        stats.noConnect++;
        continue;
      }
      const [dx, dy] = DIR[g.side];
      if (ground.has(p.net) && g.side === 'bottom') {
        chk(await eda.sch_SourcePrimitiveWire.add({ ...id, line: [[px, py], [px, py - 10]] }), 'wire ' + pl.ref);
        chk(await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...id, type: 'Ground', net: p.net, x: px, y: py - 10 }), 'gnd ' + pl.ref);
        stats.wires++; stats.flags++;
      } else if (supply.has(p.net) && g.side === 'top') {
        chk(await eda.sch_SourcePrimitiveWire.add({ ...id, line: [[px, py], [px, py + 10]] }), 'wire ' + pl.ref);
        chk(await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...id, type: 'Power', net: p.net, x: px, y: py + 10 }), 'pwr ' + pl.ref);
        stats.wires++; stats.flags++;
      } else {
        const L = p.lead;
        chk(await eda.sch_SourcePrimitiveWire.add({ ...id, line: [[px, py], [px + dx * L, py + dy * L]], net: p.net }), 'lead ' + pl.ref);
        stats.wires++;
      }
    }
  }
  // property fixes (see gen_schematic.py docstring)
  for (const [ref, { pl, ids }] of byRef) {
    const got = chk(await eda.sch_SourcePrimitiveComponent.get({ ...id, primitiveId: ids[0] }), 'get ' + ref);
    const props = {};
    for (const [k, v] of Object.entries(got.properties || {})) if (!RESERVED.has(k) && v !== null && v !== undefined) props[k] = String(v);
    let changed = pl.multiPart;
    const want = await libName(pl.lcsc);
    if (want && props.Name !== want) { props.Name = want; changed = true; }
    if (pl.dnp && props['Add into BOM'] !== 'no') { props['Add into BOM'] = 'no'; changed = true; }
    if (!changed) continue;
    for (const pid of ids) {
      chk(await eda.sch_SourcePrimitiveComponent.update({ ...id, primitiveId: pid, properties: props }), 'update ' + ref);
      stats.propertyFixes++;
    }
  }
}
let persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 120000 });
if (!persisted.ok) log.push('persist (tmp): ' + JSON.stringify(persisted.error));

// ---- swap the pages into the board's schematic --------------------------------
// A full rebuild also drops generated pages that are no longer in PLAN (a sheet was renamed or
// renumbered, e.g. 09_RELAY_CELL -> 10_RELAY_CELL); a partial rebuild never touches other pages.
const replaced = (p) => wanted.some((w) => w.name === p.name) || ['P1', 'ZZ_TEST', 'ZZ_BUILD_TMP'].includes(p.name) ||
  /^BUILD\d*_/.test(p.name) || (!only && /^\d{2}_[A-Z0-9_]+$/.test(p.name));
const keep = sch.page.filter((p) => !replaced(p));
const copied = {};
const finalNames = async () => {
  for (const pg of wanted) await renamePage(pageUuid[pg.name], pg.name);
  await ready();
};
if (keep.length === 0) {
  const pcbUuid = boards[0].pcb && boards[0].pcb.uuid;
  if (mainUuid && !(await eda.dmt_Schematic.deleteSchematic(mainUuid))) throw new Error('deleteSchematic failed: ' + sch.name);
  await settle();
  await finalNames();
  const nb = await eda.dmt_Board.createBoard(tmpUuid, pcbUuid);
  if (!nb) throw new Error('createBoard failed');
  log.push(`schematic ${tmpName} is now on board ${nb} (was ${sch.name} on ${boards[0].name})`);
  mainUuid = tmpUuid;
  Object.assign(copied, pageUuid);
} else {
  for (const p of sch.page) {
    if (replaced(p) && !(await eda.dmt_Schematic.deleteSchematicPage(p.uuid))) throw new Error('deleteSchematicPage failed: ' + p.name);
  }
  await settle();
  await refresh();
  await finalNames();
  for (const pg of wanted) {
    const c = await eda.dmt_Schematic.copySchematicPage(pageUuid[pg.name], mainUuid);
    if (!c) throw new Error('copySchematicPage failed: ' + pg.name);
    copied[pg.name] = c;
  }
  await refresh();
  if (!(await eda.dmt_Schematic.deleteSchematic(tmpUuid))) log.push('could not delete the temporary schematic ' + tmpName);
}
await refresh();
const names = sch.page.map((p) => p.name);
const missing = wanted.filter((w) => !names.includes(w.name)).map((w) => w.name);
if (missing.length) throw new Error('pages missing: ' + missing.join(', ') + ' (have ' + names.join(', ') + ')');
// keep PLAN order (other pages after them)
try {
  const order = PLAN.pages.map((p) => sch.page.find((x) => x.name === p.name)).filter(Boolean).map((p) => p.uuid);
  const rest = sch.page.filter((p) => !order.includes(p.uuid)).map((p) => p.uuid);
  await eda.dmt_Schematic.reorderSchematicPages(sch.uuid, [...order, ...rest]);
} catch (e) { log.push('reorder: ' + e); }
persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 120000 });
if (!persisted.ok) log.push('persist: ' + JSON.stringify(persisted.error));
await refresh();
return { stats, pages: sch.page.map((p) => p.name), pageUuid: copied, log: log.slice(0, 80) };
