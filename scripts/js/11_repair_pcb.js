// 11_repair_pcb.js - rip up what the last DRC flagged, so the autorouter can redo just those connections.
//
// The fast router occasionally writes back crossings it did not see itself (its "merge collinear
// segments" clean-up can join two same-layer pieces of a track across the place where it had hopped
// to another layer).  This removes every track / via named in a clearance or connection violation
// and the finishing pours (TOP / Inner2 / BOTTOM; 09_finish_pcb.js pours them again), then
// 07_route_pcb.js is run again with engineConfig.keepExisting so the rest of the routing stays.
// Locked tracks and vias (the hand routing from gen_pcb.py) are left alone and listed in lockedFlagged;
// check_pcb.py then checks from the Gerber drill files that every planned via is still there.
// returns: { violations, lines, vias, nets: [...], lockedFlagged: [...] }
const pcb = (await eda.dmt_Pcb.getAllPcbsInfo())[0];
const tab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab, 60000);
await eda.dmt_EditorControl.activateDocument(tab);

const drc = await eda.pcb_Drc.checkDetailed({ includeGroups: false });
const lineIds = new Set();
const viaIds = new Set();
for (const v of drc.violations || []) {
  for (const [id, type] of [[v.obj1, v.obj1Type], [v.obj2, v.obj2Type]]) {
    if (!id) continue;
    if (type === 'Track') lineIds.add(id);
    if (type === 'Via' || type === 'Hole') viaIds.add(id);
  }
}
const nets = new Set();
const lockedFlagged = [];   // hand-routed (locked) tracks and vias are never ripped up: reported instead
let lines = 0;
let vias = 0;
for (const id of lineIds) {
  const l = await eda.pcb_PrimitiveLine.get(id);
  if (!l) continue;
  if (l.getState_PrimitiveLock()) {
    lockedFlagged.push(l.getState_Net());
    continue;
  }
  nets.add(l.getState_Net());
  await eda.pcb_PrimitiveLine.delete(id);
  lines++;
}
for (const id of viaIds) {
  const v = await eda.pcb_PrimitiveVia.get(id);
  if (!v) continue;
  if (v.getState_PrimitiveLock()) {   // hand-placed vias too (relay coil feed, J1 power pads)
    lockedFlagged.push(v.getState_Net());
    continue;
  }
  nets.add(v.getState_Net());
  await eda.pcb_PrimitiveVia.delete(id);
  vias++;
}
for (const p of (await eda.pcb_PrimitivePour.getAll()) || []) {
  if (p.getState_Layer() !== 15) await eda.pcb_PrimitivePour.delete(p.getState_PrimitiveId());
}
await eda.pcb_Document.save();
return { violations: (drc.violations || []).length, lines, vias, nets: [...nets].sort(), lockedFlagged };
