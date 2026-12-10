// 12_pcb_3d_images.js - 3D pictures of the board from the PCB 3D preview tab (works headless: WebGPU).
// Run with --ext-uuid eda.  args: { outDir, name, views: [{ tag, position:{x,y,z}, target, up, isOrth, scale }] }
// Coordinates are PCB units (mil), board centre about (1968.5, 1968.5); z points out of the top side.
const A = __CLI__.args || {};
const name = A.name || 'fra-10m';
const out = { files: [], log: [] };
const pcb = (await eda.dmt_Pcb.getAllPcbsInfo())[0];
const tab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab, 60000);
await eda.dmt_EditorControl.activateDocument(tab);
// A preview tab left over from an earlier run is reused by openPcb3DPreview but no longer renders:
// close it and open a fresh one.
const old = await eda.dmt_EditorControl.openPcb3DPreview(tab);
if (old) await eda.dmt_EditorControl.closeDocument(old);
const pv = await eda.dmt_EditorControl.openPcb3DPreview(tab);
if (!pv) throw new Error('3D preview did not open');
await eda.dmt_EditorControl.waitForDocumentReady(pv, 60000);
await eda.dmt_EditorControl.activateDocument(pv);
await new Promise((r) => setTimeout(r, 15000)); // component models stream in after the window is ready
try {
  out.engine = await eda.pcb_3DPreview.getEngineInfo();
} catch (e) {
  out.log.push('engine info: ' + e.message); // informative only
}
// The orthographic zoom ("scale") counts in device pixels: on a Retina screen (devicePixelRatio 2)
// the same scale drew the board at half the size.  The scales in eeda.py are for a ratio of 1.
const dpr = Number(globalThis.devicePixelRatio) || 1;
out.devicePixelRatio = dpr;
for (const v of A.views || []) {
  const { tag, ...pose } = v;
  if (pose.scale) pose.scale *= dpr;
  await eda.pcb_3DPreview.setCamera(pose);
  await new Promise((r) => setTimeout(r, 4000));
  const img = await eda.dmt_EditorControl.getCurrentRenderedAreaImage(pv);
  if (!img) {
    out.log.push(tag + ': no image');
    continue;
  }
  const fname = `${name}_3d_${tag}.png`;
  const ok = await eda.sys_FileSystem.saveFileToFileSystem(A.outDir, new File([img], fname), fname);
  out.files.push({ what: '3d_' + tag, name: fname, ok, bytes: img.size });
}
await eda.dmt_EditorControl.closeDocument(pv);
return out;
