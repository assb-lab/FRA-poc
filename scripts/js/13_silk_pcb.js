// 13_silk_pcb.js - silkscreen after routing (eeda.py pcb-silk).
//
// gen_pcb.py places the designators and labels before routing, when only the hand-placed vias are
// known.  This script is run twice once the board is routed:
//   args {}                       -> every via on the board (x, y, d in mil) for gen_pcb.py --silk
//   args { apply: true, designators, hiddenDesignators, texts }  (pcb_plan.json after --silk)
//                                 -> designators moved, the TOP silk labels drawn again, DRC, save;
//                                    returns the real text boxes like 06_build_pcb.js (check_pcb.py silk)
// Nothing else on the board is touched.  Units: mil, Y up.  No ordering API is used.
const A = Object.assign({ apply: false, drcSample: 40 }, __CLI__.args || {});
const TOP_SILK = 3;
const pcb = (await eda.dmt_Pcb.getAllPcbsInfo())[0];
const tab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab, 60000);
await eda.dmt_EditorControl.activateDocument(tab);
const r2 = (v) => Math.round(v * 100) / 100;
const out = {};

out.vias = ((await eda.pcb_PrimitiveVia.getAll()) || []).map((v) => ({
  net: v.getState_Net(), x: r2(v.getState_X()), y: r2(v.getState_Y()), d: r2(v.getState_Diameter()),
  locked: !!v.getState_PrimitiveLock(),
}));
if (!A.apply) return out;

let stage = 'designators';
try {
  let font = 'default';
  const desAttr = {};   // designator -> attribute primitive id
  for (const c of (await eda.pcb_PrimitiveComponent.getAll()) || []) {
    const ids = (await eda.pcb_PrimitiveAttribute.getAllPrimitiveId(c.getState_PrimitiveId())) || [];
    const attrs = ids.length ? (await eda.pcb_PrimitiveAttribute.get(ids)) || [] : [];
    for (const a of attrs) {
      if (a.getState_Key() === 'Designator') {
        desAttr[c.getState_Designator()] = a.getState_PrimitiveId();
        font = a.getState_FontFamily() || font;
      }
    }
  }
  const bbox = async (id) => {
    const b = await eda.pcb_Primitive.getPrimitivesBBox([id]);
    return b ? [b.minX, b.minY, b.maxX, b.maxY].map(r2) : null;
  };
  out.silk = { designators: [], texts: [], hidden: [], missing: [] };
  for (const d of A.designators) {
    stage = 'designator ' + d.ref;
    const id = desAttr[d.ref];
    if (!id) { out.silk.missing.push(d.ref); continue; }
    await eda.pcb_PrimitiveAttribute.modify(id, {
      layer: TOP_SILK, x: d.x, y: d.y, rotation: d.rot, fontSize: d.size, lineWidth: d.line,
      alignMode: 5, keyVisible: false, valueVisible: true, mirror: false,
    });
    out.silk.designators.push({ ref: d.ref, box: await bbox(id) });
  }
  for (const ref of A.hiddenDesignators || []) {
    const id = desAttr[ref];
    if (!id) { out.silk.missing.push(ref); continue; }
    await eda.pcb_PrimitiveAttribute.modify(id, { keyVisible: false, valueVisible: false });
    out.silk.hidden.push(ref);
  }
  // the labels 06_build_pcb.js drew (free strings on TOP silk) are drawn again at their new places
  stage = 'labels';
  let removed = 0;
  for (const s of (await eda.pcb_PrimitiveString.getAll()) || []) {
    if (s.getState_Layer() !== TOP_SILK) continue;
    await eda.pcb_PrimitiveString.delete(s.getState_PrimitiveId());
    removed++;
  }
  out.labelsRemoved = removed;
  for (const t of A.texts) {
    stage = 'text ' + t.text;
    const r = await eda.pcb_PrimitiveString.create(TOP_SILK, t.x, t.y, t.text, font, t.size, t.line, 5, t.rot,
      false, 0, false, true);
    if (!r) throw new Error('text not created: ' + t.text);
    out.silk.texts.push({ text: t.text, box: await bbox(r.getState_PrimitiveId()) });
  }

  stage = 'drc';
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
    state: drc.state, error: drc.error, totalCount: drc.totalCount, failedItems: drc.failedItems, byRule,
    sample: (drc.violations || []).slice(0, A.drcSample).map((v) => ({
      rule: v.ruleName, type: v.errorType, layers: v.layerIds, at: [Math.round(v.position.x), Math.round(v.position.y)],
      obj1: v.obj1, obj1Type: v.obj1Type, obj2: v.obj2, obj2Type: v.obj2Type, why: v.explanation,
    })),
  };
  stage = 'save';
  out.saved = await eda.pcb_Document.save();
} catch (e) {
  throw new Error('[' + stage + '] ' + e.message);
}
return out;
