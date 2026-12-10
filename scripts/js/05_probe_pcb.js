// 05_probe_pcb.js - open the PCB, make it a 4-layer board, pull the schematic in and dump footprint geometry.
//
// args: { expected: <component count>, forceImport: bool }
// returns: { pcb, layers, imported, comps: [{ des, x, y, rot, layer, fp, bb:{minX,minY,maxX,maxY}, pads:[{n,x,y,net,pad,hole,layer}] }] }
// pad layer: 1 TOP, 2 BOTTOM, 12 MULTI.  Some SMD pads carry a hole size in the library footprint (the
// USB-C power pads): only a MULTI pad is drilled, so gen_pcb.py takes the layer, not the hole, as "through-hole".
// Units are mil, Cartesian (Y up).  gen_pcb.py turns this into footprint-relative geometry.
const A = Object.assign({ expected: 0, forceImport: false }, __CLI__.args || {});

const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
if (!pcbs || !pcbs.length) throw new Error('project has no PCB document');
const pcb = pcbs[0];
const tab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab, 60000);
await eda.dmt_EditorControl.activateDocument(tab);

const out = { pcb: { uuid: pcb.uuid, name: pcb.name } };
if ((await eda.pcb_Layer.getTheNumberOfCopperLayers()) !== 4) {
  out.setLayers = await eda.pcb_Layer.setTheNumberOfCopperLayers(4);
}
let comps = await eda.pcb_PrimitiveComponent.getAll();
if (A.forceImport || comps.length !== A.expected) {
  out.imported = await eda.pcb_Document.importChanges(undefined, true);
  comps = await eda.pcb_PrimitiveComponent.getAll();
}
out.layers = JSON.parse(JSON.stringify(await eda.pcb_Layer.getAllLayers()))
  .filter((l) => [1, 2, 15, 16].includes(l.id))
  .map((l) => ({ id: l.id, name: l.name, status: l.layerStatus }));
out.comps = [];
for (const c of comps) {
  const id = c.getState_PrimitiveId();
  const pins = (await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || [];
  const bb = await eda.pcb_Primitive.getPrimitivesBBox([id]);
  out.comps.push({
    id,
    des: c.getState_Designator(),
    x: c.getState_X(),
    y: c.getState_Y(),
    rot: c.getState_Rotation(),
    layer: c.getState_Layer(),
    fp: c.getState_Footprint().name,
    bb: JSON.parse(JSON.stringify(bb)),
    pads: pins.map((p) => ({
      n: p.getState_PadNumber(),
      x: p.getState_X(),
      y: p.getState_Y(),
      net: p.getState_Net(),
      pad: p.getState_Pad(),
      hole: p.getState_Hole(),
      layer: p.getState_Layer(),
    })),
  });
}
return out;
