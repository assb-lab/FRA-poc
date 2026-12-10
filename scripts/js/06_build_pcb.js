// 06_build_pcb.js - apply the PCB plan from gen_pcb.py (prefixed as `const PLAN = {...}` in build/06_build_pcb.gen.js).
//
//  1. remove everything a previous run created (tracks, vias, pours, regions, outline, free pads/texts)
//  2. move every component to its planned position / rotation on TOP and check the pads landed
//     where gen_pcb.py computed them (catches rotation-convention mistakes)
//  2b. hand-routed copper (PLAN.preroutes: locked tracks, kept by the router)
//  3. board outline, isolation band if the plan has one (no tracks / fills / pours on any layer),
//     keep-outs, Inner1 ground plane(s), mounting holes, test pads
//  4. silkscreen: every designator moved to the position gen_pcb.py chose (centred, so the text box
//     is where gen_pcb.py computed it), labels; the real text boxes are returned for check_pcb.py
//  5. save
// Units: mil, Y up; polygon sources use the same Y sign as component coordinates (see gen_pcb.svg_poly).
// No ordering API is used.
const L = { TOP: 1, BOTTOM: 2, TOP_SILK: 3, OUTLINE: 11, MULTI: 12, INNER1: 15, INNER2: 16 };
const out = { log: [] };

const pcb = (await eda.dmt_Pcb.getAllPcbsInfo())[0];
const tab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab, 60000);
await eda.dmt_EditorControl.activateDocument(tab);

// ---------------------------------------------------------------- 1. clean slate
let stage = 'start';
// Repeat until nothing is left: right after importChanges() the editor can still be swapping
// primitives, and one pass once left ~100 old tracks behind.  Those tracks then gave their
// nets to unconnected pads they touched once the parts were moved (U16.5 -> DB_N).
async function wipe(cls, keep) {
  stage = 'wipe ' + cls;
  let total = 0;
  for (let pass = 0; pass < 5; pass++) {
    const all = (await eda[cls].getAll()) || [];
    const ids = all.filter((p) => !keep || !keep(p)).map((p) => p.getState_PrimitiveId());
    if (!ids.length) return total;
    for (const id of ids) await eda[cls].delete(id);
    total += ids.length;
  }
  throw new Error(cls + ': primitives still there after 5 passes');
}
try {
out.removed = {
  lines: await wipe('pcb_PrimitiveLine'),
  arcs: await wipe('pcb_PrimitiveArc'),
  vias: await wipe('pcb_PrimitiveVia'),
  pours: await wipe('pcb_PrimitivePour'),
  regions: await wipe('pcb_PrimitiveRegion'),
  fills: await wipe('pcb_PrimitiveFill'),
  polylines: await wipe('pcb_PrimitivePolyline'),
  strings: await wipe('pcb_PrimitiveString'),
  pads: await wipe('pcb_PrimitivePad', (p) => !/^(TP|MH)\d+$/.test(p.getState_PadNumber() || '')),
};

// ---------------------------------------------------------------- 2. placement
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {};
for (const c of comps) byDes[c.getState_Designator()] = c.getState_PrimitiveId();
const missing = PLAN.placements.filter((p) => !byDes[p.ref]).map((p) => p.ref);
if (missing.length) throw new Error('components not on the PCB: ' + missing.join(','));
stage = 'place';
for (const p of PLAN.placements) {
  stage = 'place ' + p.ref;
  await eda.pcb_PrimitiveComponent.modify(byDes[p.ref], { layer: L.TOP, x: p.x, y: p.y, rotation: p.rot });
}
stage = 'verify pads';
let maxErr = 0;
const bad = [];
for (const p of PLAN.placements) {
  const pins = (await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(byDes[p.ref])) || [];
  const got = {};
  for (const q of pins) got[q.getState_PadNumber()] = [q.getState_X(), q.getState_Y()];
  for (const q of p.pads) {
    const g = got[q.n];
    if (!g) continue;
    const e = Math.hypot(g[0] - q.x, g[1] - q.y);
    maxErr = Math.max(maxErr, e);
    if (e > 2 && bad.length < 12) bad.push({ ref: p.ref, pad: q.n, plan: [q.x, q.y], got: g });
  }
}
out.placement = { moved: PLAN.placements.length, maxPadError: Math.round(maxErr * 100) / 100, bad };
if (bad.length) throw new Error('pad positions differ from the plan: ' + JSON.stringify(bad.slice(0, 4)));

// ---------------------------------------------------------------- 2a. 3D models
// Parts whose library device has no 3D model (PLAN.model3D: designator -> system-library model
// name) get one linked to the project-library copy of their device; the PCB component shows it
// at once.  Every component still without a model is listed in out.model3D.missing.
stage = '3d models';
out.model3D = { linked: [], missing: [] };
for (const [ref, name] of Object.entries(PLAN.model3D || {})) {
  const c = await eda.pcb_PrimitiveComponent.get(byDes[ref]);
  const m = c.getState_Model3D();
  if (m && m.uuid && String(m.name).toLowerCase() === name.toLowerCase()) continue;
  const hits = (await eda.lib_3DModel.search(name, undefined, undefined, 20, 1)) || [];
  const hit = hits.find((h) => String(h.name).toLowerCase() === name.toLowerCase());
  if (!hit) throw new Error('3D model not in the library: ' + name);
  const dev = c.getState_Component();
  const devUuid = typeof dev.uuid === 'object' ? dev.uuid.uuid : dev.uuid;
  const ok = await eda.lib_Device.modify(devUuid, dev.libraryUuid, undefined, undefined,
    { model3D: { libraryUuid: hit.libraryUuid, uuid: hit.uuid } });
  if (!ok) throw new Error('could not link a 3D model to ' + ref);
  out.model3D.linked.push(ref + ' -> ' + hit.name);
}
for (const [ref, id] of Object.entries(byDes)) {
  const m = (await eda.pcb_PrimitiveComponent.get(id)).getState_Model3D();
  if (!m || !m.uuid) out.model3D.missing.push(ref);
}

// ---------------------------------------------------------------- 2b. optional hand-routed copper
stage = 'preroutes';
out.preroutes = { lines: 0, vias: 0 };
for (const l of (PLAN.preroutes || {}).lines || []) {
  for (let i = 1; i < l.pts.length; i++) {
    const [a, b] = [l.pts[i - 1], l.pts[i]];
    if (await eda.pcb_PrimitiveLine.create(l.net, l.layer || L.TOP, a[0], a[1], b[0], b[1], l.w, true)) out.preroutes.lines++;
  }
}
for (const v of (PLAN.preroutes || {}).vias || []) {
  if (await eda.pcb_PrimitiveVia.create(v.net, v.x, v.y, v.h, v.d, 0, null, null, true)) out.preroutes.vias++;
}

// ---------------------------------------------------------------- 3. board features
stage = 'board features';
const poly = (src) => {
  const p = eda.pcb_MathPolygon.createPolygon(src);
  if (!p) throw new Error('bad polygon ' + JSON.stringify(src).slice(0, 120));
  return p;
};
out.outline = !!(await eda.pcb_PrimitivePolyline.create('', L.OUTLINE, poly(PLAN.outline), 10, true));
// no tracks (5), fills (6) or pours (7) inside the isolation band, on every copper layer
out.band = PLAN.band
  ? !!(await eda.pcb_PrimitiveRegion.create(L.MULTI, poly(PLAN.band.poly), [5, 6, 7], PLAN.band.name, 4, true))
  : 'none (no isolation band on this board)';
// extra keep-outs (J1 power-pad comb on TOP, NPTH discs on every layer: see gen_pcb.usb_guard)
out.keepouts = 0;
for (const k of PLAN.keepouts || []) {
  if (await eda.pcb_PrimitiveRegion.create(k.layer, poly(k.poly), k.rules, k.name, 4, true)) out.keepouts++;
}
// solder mask openings over the guard rings: a stroke on the TOP solder mask layer removes the mask.
// pcb_PrimitiveLine.create() fails on non-copper layers in 4.1.126 ("reading 'primitiveId'"),
// a polyline works.
out.maskOpenings = 0;
for (const m of PLAN.maskOpenings || []) {
  const src = [m.pts[0][0], m.pts[0][1], 'L', ...m.pts.slice(1).flat()];
  if (await eda.pcb_PrimitivePolyline.create('', m.layer, poly(src), m.w, true)) out.maskOpenings++;
}
out.pours = [];
for (const [i, p] of PLAN.pours.entries()) {
  const r = await eda.pcb_PrimitivePour.create(p.net, L.INNER1, poly(p.poly), 'solid', false, p.name + '_IN1', i, 10, false);
  out.pours.push(r ? r.getState_Net() + '@' + r.getState_Layer() : 'FAILED ' + p.name);
}
out.holes = 0;
for (const [i, h] of PLAN.holes.entries()) {
  const r = await eda.pcb_PrimitivePad.create(L.MULTI, 'MH' + (i + 1), h.x, h.y, 0, ['ELLIPSE', h.d, h.d], '',
    ['ROUND', h.d], 0, 0, 0, false, 0, undefined, null, null, true);
  if (r) out.holes++;
}
out.testPads = 0;
for (const t of PLAN.testPads) {
  const r = await eda.pcb_PrimitivePad.create(L.TOP, t.name, t.x, t.y, 0, ['ELLIPSE', t.d, t.d], t.net,
    null, 0, 0, 0, false, 1, undefined, null, null, true);
  if (r) out.testPads++;
}
// ---------------------------------------------------------------- 4. silkscreen
stage = 'silkscreen';
let font = 'default';
const desAttr = {};   // designator -> attribute primitive id
for (const c of comps) {
  const ids = (await eda.pcb_PrimitiveAttribute.getAllPrimitiveId(c.getState_PrimitiveId())) || [];
  const attrs = ids.length ? (await eda.pcb_PrimitiveAttribute.get(ids)) || [] : [];
  for (const a of attrs) {
    if (a.getState_Key() === 'Designator') {
      desAttr[c.getState_Designator()] = a.getState_PrimitiveId();
      font = a.getState_FontFamily() || font;
    }
  }
}
out.font = font;
const bbox = async (id) => {
  const b = await eda.pcb_Primitive.getPrimitivesBBox([id]);
  return b ? [b.minX, b.minY, b.maxX, b.maxY].map((v) => Math.round(v * 100) / 100) : null;
};
out.silk = { designators: [], texts: [], hidden: [], missing: [] };
for (const d of PLAN.designators) {
  stage = 'designator ' + d.ref;
  const id = desAttr[d.ref];
  if (!id) { out.silk.missing.push(d.ref); continue; }
  await eda.pcb_PrimitiveAttribute.modify(id, {
    layer: L.TOP_SILK, x: d.x, y: d.y, rotation: d.rot, fontSize: d.size, lineWidth: d.line,
    alignMode: 5, keyVisible: false, valueVisible: true, mirror: false,
  });
  out.silk.designators.push({ ref: d.ref, box: await bbox(id) });
}
for (const ref of PLAN.hiddenDesignators || []) {
  const id = desAttr[ref];
  if (!id) { out.silk.missing.push(ref); continue; }
  await eda.pcb_PrimitiveAttribute.modify(id, { keyVisible: false, valueVisible: false });
  out.silk.hidden.push(ref);
}
// other component attributes (value, manufacturer part, ...) stay hidden
for (const t of PLAN.texts) {
  stage = 'text ' + t.text;
  const r = await eda.pcb_PrimitiveString.create(L.TOP_SILK, t.x, t.y, t.text, font, t.size, t.line, 5, t.rot,
    false, 0, false, true);
  if (!r) throw new Error('text not created: ' + t.text);
  out.silk.texts.push({ text: t.text, box: await bbox(r.getState_PrimitiveId()) });
}
out.texts = out.silk.texts.length;
out.designators = out.silk.designators.length;

stage = 'save';
out.saved = await eda.pcb_Document.save();
} catch (e) {
  throw new Error('[' + stage + '] ' + e.message);
}
return out;
