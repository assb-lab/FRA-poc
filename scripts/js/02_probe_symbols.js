// 02_probe_symbols.js — resolve LCSC codes in the EasyEDA system library and dump
// every sub-part's pin table (number, name, side, electrical direction) plus the
// footprint/3D binding. Read-only. Args: {"lcsc": ["C110074", ...]}
const out = {};
for (const code of (__CLI__.args || {}).lcsc || []) {
  try {
    const d = await eda.lib_Device.getByLcscIds(code);
    if (!d) { out[code] = { error: 'not found' }; continue; }
    const parts = [];
    const first = await eda.lib_Symbol.getGeometry(d.symbol.uuid, d.libraryUuid);
    if (first) {
      parts.push(first);
      const base = (first.subPartName || '').replace(/\.\d+$/, '');
      if (/\.\d+$/.test(first.subPartName || '')) {
        for (let k = 2; k <= 12; k++) {
          const g = await eda.lib_Symbol.getGeometry(d.symbol.uuid, d.libraryUuid, base + '.' + k);
          if (!g || g.subPartName !== base + '.' + k) break;
          parts.push(g);
        }
      }
    }
    out[code] = {
      name: d.name,
      libraryUuid: d.libraryUuid,
      symbolUuid: d.symbol.uuid,
      footprintUuid: d.footprint && d.footprint.uuid,
      model3D: d.model3DName,
      mpn: d.otherProperty && d.otherProperty['Manufacturer Part'],
      footprintName: d.otherProperty && d.otherProperty['Supplier Footprint'],
      jlcClass: d.otherProperty && d.otherProperty['JLCPCB Part Class'],
      datasheet: d.otherProperty && d.otherProperty['Datasheet'],
      parts: parts.map((g) => ({
        subPartName: g.subPartName,
        bodyBBox: g.bodyBBox,
        pins: g.pins.map((p) => ({ n: p.pinNumber, name: p.pinName, x: p.x, y: p.y, side: p.side, len: p.length, dir: p.direction })),
      })),
    };
  } catch (e) {
    out[code] = { error: String(e) };
  }
}
return out;
