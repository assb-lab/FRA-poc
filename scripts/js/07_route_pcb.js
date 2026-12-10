// 07_route_pcb.js - start the autorouter (fast engine) on the active PCB and return the job id.
//
// args: { engineConfig: {...} }   (built by eeda.py from build/pcb_route.json)
// Layer use: TOP / BOTTOM / Inner2 route signals, Inner1 is the split ground plane (GND / GND_USB)
// that ground pads reach through vias.  Poll with 08_job_status.js; geometry is committed only when
// the job reaches "completed".
const A = __CLI__.args || {};
const PLAN_KEEP = !!(A.engineConfig && A.engineConfig.keepExisting); // keep hand-routed copper only when asked
const pcb = (await eda.dmt_Pcb.getAllPcbsInfo())[0];
const tab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab, 60000);
await eda.dmt_EditorControl.activateDocument(tab);
const job = await eda.pcb_Document.startAutoRouting({
  optimization: 2, // ULTRA_FAST
  existingPrimitiveMode: PLAN_KEEP ? 'keep' : 'remove',
  engineConfig: A.engineConfig || {},
});
return { job };
