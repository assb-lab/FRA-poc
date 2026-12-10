// 09_finish_pcb.js - after routing: drop router vias inside SMD pads, ground pours on TOP / Inner2 /
// BOTTOM, rebuild all copper, DRC, save.
//
// args: { pours: [{net, poly, name}], smdPads: [[x0, y0, x1, y1]], layers: [1, 16, 2], drcSample: <n> }
//       (pours and smdPads from build/pcb_plan.json, mil)
// The Inner1 planes were created by 06_build_pcb.js before routing.
// The router takes a library SMD pad that carries a hole size (J1's power pads) for a through-hole pad
// and drops its plane via in the middle of it.  Such an unlocked via is deleted here; the DRC below
// reports a connection error if it was needed (the hand-placed via next to those pads makes it spare).
// returns: copper statistics, deleted in-pad vias, DRC state / totals grouped by rule and error type,
// a sample of violations.
const A = Object.assign({ layers: [1, 16, 2], drcSample: 40, smdPads: [] }, __CLI__.args || {});
const pcb = (await eda.dmt_Pcb.getAllPcbsInfo())[0];
const tab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab, 60000);
await eda.dmt_EditorControl.activateDocument(tab);
const out = { pours: [], inPadVias: [] };

for (const v of (await eda.pcb_PrimitiveVia.getAll()) || []) {
  if (v.getState_PrimitiveLock()) continue;
  const x = v.getState_X();
  const y = v.getState_Y();
  if (A.smdPads.some(([x0, y0, x1, y1]) => x > x0 && x < x1 && y > y0 && y < y1)) {
    out.inPadVias.push({ net: v.getState_Net(), x: Math.round(x * 100) / 100, y: Math.round(y * 100) / 100 });
    await eda.pcb_PrimitiveVia.delete(v.getState_PrimitiveId());
  }
}

// drop earlier finishing pours (anything not on Inner1), then pour each region on each outer/inner layer
for (const p of (await eda.pcb_PrimitivePour.getAll()) || []) {
  if (p.getState_Layer() !== 15) await eda.pcb_PrimitivePour.delete(p.getState_PrimitiveId());
}
for (const layer of A.layers) {
  for (const [i, p] of (A.pours || []).entries()) {
    const poly = eda.pcb_MathPolygon.createPolygon(p.poly);
    const r = await eda.pcb_PrimitivePour.create(p.net, layer, poly, 'solid', false, p.name + '_L' + layer, i, 10, false);
    out.pours.push(r ? p.net + '@' + layer : 'FAILED ' + p.name + '@' + layer);
  }
}
out.rebuild = await eda.pcb_PrimitivePour.rebuildAllCopperRegions();

out.copper = {
  lines: ((await eda.pcb_PrimitiveLine.getAll()) || []).length,
  arcs: ((await eda.pcb_PrimitiveArc.getAll()) || []).length,
  vias: ((await eda.pcb_PrimitiveVia.getAll()) || []).length,
};

let drc;
try {
  drc = await eda.pcb_Drc.checkDetailed({ includeGroups: true });
} catch (e) {
  drc = { state: 'error', error: e.message, violations: [] };
}
const byRule = {};
for (const v of drc.violations || []) {
  const k = v.ruleName + ' / ' + v.errorType;
  byRule[k] = (byRule[k] || 0) + 1;
}
out.drc = {
  state: drc.state,
  error: drc.error,
  totalCount: drc.totalCount,
  failedItems: drc.failedItems,
  groups: drc.groups,
  byRule,
  sample: (drc.violations || []).slice(0, A.drcSample).map((v) => ({
    rule: v.ruleName, type: v.errorType, layers: v.layerIds, at: [Math.round(v.position.x), Math.round(v.position.y)],
    obj1: v.obj1, obj1Type: v.obj1Type, obj2: v.obj2, obj2Type: v.obj2Type, why: v.explanation,
  })),
};
out.saved = await eda.pcb_Document.save();
return out;
