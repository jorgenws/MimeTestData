#!/usr/bin/env node
// Detector adapter: file-type (independent JS implementation, Node ecosystem).
// Imported by absolute path (FILETYPE_MODULE) so cwd/NODE_PATH don't matter.
// Like the Python `filetype` lib it only knows binary formats and returns
// undefined otherwise; that abstention is handled downstream.

const TOOL = "filetype-node";
const modulePath = process.env.FILETYPE_MODULE || "/opt/node/node_modules/file-type/index.js";

const { fileTypeFromFile } = await import(modulePath);

for (const path of process.argv.slice(2)) {
  let rec;
  try {
    const r = await fileTypeFromFile(path);
    rec = r
      ? { path, tool: TOOL, mime: r.mime, raw: `${r.mime} ext=${r.ext}` }
      : { path, tool: TOOL, mime: null, raw: null };
  } catch (e) {
    rec = { path, tool: TOOL, mime: null, raw: null, error: String(e && e.message || e) };
  }
  process.stdout.write(JSON.stringify(rec) + "\n");
}
