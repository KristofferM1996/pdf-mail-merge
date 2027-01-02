// Starts the built page's own Python and runs the example list, so a broken build is never published.
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const site = resolve(process.argv[2] ?? '_site');
const { loadPyodide } = await import(pathToFileURL(`${site}/pyodide/pyodide.mjs`));
const python = await loadPyodide({ indexURL: `${site}/pyodide/` });
python.unpackArchive(new Uint8Array(await readFile(`${site}/program.zip`)), 'zip', { extractDir: '/app' });
python.runPython("import sys; sys.path.insert(0, '/app')\nfrom demo_site.playground import Run");
const run = tricks => JSON.parse(python.runPython(`
import json
run = Run(${JSON.stringify(tricks)}); rows = json.loads(run.check()); run.make(0, 1000)
result = json.dumps([run.count_right(), len(run.paths), sorted({reason for _, reason in rows if reason})]); run.close()
result`));

const [right, drafts] = run([]);
if (right !== 1000 || drafts !== 1000) throw new Error(`Expected 1000 right notices, got ${right} of ${drafts}`);

// Every mistake on the page, at the same time.
const page = await readFile(`${site}/index.html`, 'utf8');
const tricks = [...page.matchAll(/type="checkbox" value="(\w+)"/g)].map(found => found[1]);
const [stillRight, made, reasons] = run(tricks);
if (stillRight !== made || reasons.length !== tricks.length - 1) throw new Error(`${stillRight} of ${made} right, stopped for: ${reasons.join(', ')}`);
console.log(`The demo works: 1000 right drafts, and with all ${tricks.length} mistakes ${made} right drafts`);
