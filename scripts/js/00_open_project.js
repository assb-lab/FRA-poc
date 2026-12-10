// 00_open_project.js — open the fra-10m project inside a bare editor session.
//   EasyEDA-Pro open --headless true                       -> session id (no --path!)
//   EasyEDA-Pro invoke --session <id> --code-file 00_open_project.js --args '{"uuid":"<sha256 of the folder path>"}'
// `python3 scripts/eeda.py open` does both steps.
//
// Why not `open --path <project>.eprj3`: in 4.1.126 that two-way-sync mode left the schematic
// in a state where modifySchematicPageName() returns false for every page of the existing
// schematic (and modifySchematicName() renamed the folder on disk but not the project tree),
// so 03_build_schematic.js could not name its pages.  Opening the project by uuid from a bare
// session (the way 01_create_project.js works) does not have that problem.
// The uuid of a local folder project (HALF_OFFLINE) is the SHA-256 of its folder path
// (no trailing slash); getAllProjectsUuid() does not list local projects, so eeda.py
// computes the uuid and passes it in.
const args = __CLI__.args || {};
const uuid = args.uuid;
if (!uuid) throw new Error('args.uuid missing (sha256 of the project folder path)');
if (!(await eda.dmt_Project.openProject(uuid))) throw new Error('openProject failed: ' + uuid);
if (!(await eda.dmt_Project.waitForReady(uuid, 60000))) throw new Error('project not ready');
const info = await eda.dmt_Project.getCurrentProjectInfo();
const sch = await eda.dmt_Schematic.getAllSchematicsInfo();
return {
  uuid,
  name: info && info.friendlyName,
  schematics: sch.map((s) => ({ name: s.name, pages: s.page.map((p) => p.name) })),
};
