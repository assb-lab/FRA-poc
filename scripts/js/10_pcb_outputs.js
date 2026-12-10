// 10_pcb_outputs.js - PCB fabrication + documentation exports into args.outDir.
// Run with --ext-uuid eda (headless file writes).  Only PCB_ManufactureData *getters* are used:
// this script never places an order of any kind.
//
// args: { outDir: "/.../projects/fra-10m/export/", name: "fra-10m" }
// Files: Gerber/drill zip, BOM + pick-and-place (xlsx, JLC format), STEP (3D), PCB PDF,
//        interactive BOM, test-point report, and a ray-traced PNG when the
//        3D engine is available (it is not in a headless session: reported, not fatal).
const A = __CLI__.args || {};
const name = A.name || 'fra-10m';
const out = { files: [], log: [] };
const pcb = (await eda.dmt_Pcb.getAllPcbsInfo())[0];
const tab = await eda.dmt_EditorControl.openDocument(pcb.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab, 60000);
await eda.dmt_EditorControl.activateDocument(tab);

const save = async (what, make, fname) => {
  let file;
  try {
    file = await make();
  } catch (e) {
    out.log.push(what + ': ' + e.message);
    return;
  }
  if (!file) {
    out.log.push(what + ': exporter returned nothing');
    return;
  }
  const ok = await eda.sys_FileSystem.saveFileToFileSystem(A.outDir, file, fname);
  out.files.push({ what, name: fname, ok, bytes: file.size });
};
const M = eda.pcb_ManufactureData;
await save('gerber', () => M.getGerberFile(name + '_gerber'), name + '_gerber.zip');
await save('bom', () => M.getBomFile(name + '_bom', 'xlsx'), name + '_bom.xlsx');
await save('cpl', () => M.getPickAndPlaceFile(name + '_cpl', 'xlsx', 'mm'), name + '_cpl.xlsx');
await save('step', () => M.get3DFile(name + '_3d', 'step', ['Component Model', 'Via', 'Silkscreen', 'Wire In Signal Layer'], 'Outfit', true),
  name + '_3d.step');
await save('pcb_pdf', () => M.getPdfFile(name + '_pcb', 'paged'), name + '_pcb.pdf');
await save('ibom', () => M.getInteractiveBomFile(name + '_ibom'), name + '_ibom.html');
// IPC-D-356A (getIpcD356AFile) is not exported: in EasyEDA Pro 4.1.126 it throws inside the exporter
// ("Cannot destructure property 'ipcFileName' ... as it is null") in a headless session, and JLCPCB
// does not need it (it runs its own netlist test from the Gerbers).
await save('testpoints', () => M.getTestPointFile(name + '_testpoints', 'xlsx'), name + '_testpoints.xlsx');

// optional ray-traced picture (unavailable in headless sessions; 12_pcb_3d_images.js uses the 3D preview)
try {
  const rt = await eda.pcb_RayTracerEngine.init();
  if (rt === undefined) {
    out.log.push('3D ray tracer not available in this session (headless)');
  } else {
    await new Promise((r) => setTimeout(r, 15000));
    const img = await eda.pcb_RayTracerEngine.exportImage();
    if (img) {
      await eda.sys_FileSystem.saveFileToFileSystem(A.outDir, img, name + '_3d.png');
      out.files.push({ what: '3d_png', name: name + '_3d.png', bytes: img.size });
    } else {
      out.log.push('3D ray tracer: no frame to export');
    }
    await eda.pcb_RayTracerEngine.dispose();
  }
} catch (e) {
  out.log.push('3D ray tracer: ' + e.message);
}
return out;
