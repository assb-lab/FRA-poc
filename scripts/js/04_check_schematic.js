// 04_check_schematic.js — finish and verify the generated schematic.
//  1. open every page (canvas), set the frame size and title-block fields
//  2. run the schematic DRC (ERC) in verbose mode
//  3. export the EasyEDA netlist, schematic PDF and per-page SVG into args.outDir
//     (inside the project root; run invoke with --ext-uuid eda so the headless
//     built-in extension may write files)
// Args: {"outDir": "/.../projects/fra-10m/export/", "export": true,
//        "titleBlock": {"Company": "...", ...}, "pageSizes": {"01_USB_ISO": "A4", ...}}  (build/sch_pages.json)
// Read-only apart from the title blocks and the export files.
const args = __CLI__.args || {};
const projectId = (await eda.dmt_Project.getCurrentProjectInfo()).uuid;
const sch = (await eda.dmt_Schematic.getAllSchematicsInfo())[0];
const out = { pages: [], log: [] };
for (const pg of sch.page) {
  const tab = await eda.dmt_EditorControl.openDocument(pg.uuid);
  if (!tab || !(await eda.dmt_EditorControl.waitForDocumentReady(tab, 60000))) throw new Error('open failed ' + pg.name);
  await eda.dmt_EditorControl.activateDocument(tab);
  // the title-block table shows these items itself; showTitle/showValue would add floating copies
  const size = (args.pageSizes || {})[pg.name] || 'A4';
  const tb = { Size: { value: size, showTitle: false, showValue: false },
    'Page Size': { value: size, showTitle: false, showValue: false } };
  for (const [k, v] of Object.entries(args.titleBlock || {})) tb[k] = { value: v, showTitle: false, showValue: false };
  try {
    await eda.dmt_Schematic.modifySchematicPageTitleBlock(true, tb);
  } catch (e) {
    out.log.push(`${pg.name}: title block ${e && (e.message || e)} ${JSON.stringify(e && e.details || {})}`);
  }
  await new Promise((r) => setTimeout(r, 300));
  const info = await eda.dmt_Schematic.getSchematicPageInfo(pg.uuid);
  out.pages.push({ name: pg.name, size: info.titleBlockData['Page Size'].value, w: info.titleBlockData.Width.value, h: info.titleBlockData.Height.value });
}
const consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 120000 });
out.consistent = consistent;
const drc = await eda.sch_Drc.check(true, false, true);
out.drc = (drc || []).map((e) => ({ type: e.type, rule: e.rule, net: e.net,
  prims: (e.primitives || []).slice(0, 4).map((p) => JSON.parse(JSON.stringify(p))) }));
const save = async (file, name) => {
  if (!file) { out.log.push('export failed: ' + name); return; }
  const ok = await eda.sys_FileSystem.saveFileToFileSystem(args.outDir, file, name);
  out.files.push({ name, ok, bytes: file.size });
};
out.files = [];
if (args.outDir) {
  await save(await eda.sch_ManufactureData.getNetlistFile('fra-10m', 'EasyEDA'), 'fra-10m_netlist.enet');
}
if (args.outDir && args.export) {
  await save(await eda.sch_ManufactureData.getExportDocumentFile('fra-10m_schematic', 'PDF',
    { theme: 'Default', lineWidth: 'Default', exportWithinFrameOnly: true, size: 'Original Size' },
    'All Schematic', { range: 'All', outputMethod: 'Merged sheet' }), 'fra-10m_schematic.pdf');
  await save(await eda.sch_ManufactureData.getExportDocumentFile('fra-10m_schematic_svg', 'SVG',
    { theme: 'Default', lineWidth: 'Default', size: 'Original Size' },
    'All Schematic', { range: 'All', outputMethod: 'Separated sheet' }), 'fra-10m_schematic_svg.zip');
}
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId, timeoutMs: 120000 });
out.persisted = persisted.ok;
return out;
