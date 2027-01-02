const $ = id => document.getElementById(id);
const el = (tag, props = {}, ...children) => { const e = Object.assign(document.createElement(tag), props); e.append(...children); return e; };
const nextFrame = () => new Promise(done => { const timer = setTimeout(done, 100); requestAnimationFrame(() => { clearTimeout(timer); done(); }); });
const number = n => n.toLocaleString('en-GB'), STEP = 25;
let python, rows = [], cells = [], people = {}, current = -1, took = null, measured;
const say = (title, text) => { $('status').textContent = title; $('detail').textContent = text; };
const time = s => { if (s < 60) return `${s.toFixed(1)} seconds`; const m = Math.round(s / 60), h = Math.floor(m / 60); return h ? `${h} ${h === 1 ? 'hour' : 'hours'}${m % 60 ? ` ${m % 60} min` : ''}` : `${m} min`; };

function bars() {
  const hand = 1000 * Number($('pace').value), all = [['By hand', hand, 'hand'], ['The program, on my PC', measured.seconds.small, '']];
  if (took) all.push(['The program, here in your browser', took, '']);
  $('by-hand').textContent = time(hand); $('pace-text').textContent = `${$('pace').value} seconds`;
  $('bars').replaceChildren(...all.flatMap(([name, seconds, type]) => { const bar = el('i'); bar.style.width = `${seconds / hand * 70}%`; return [el('span', { textContent: name }), el('div', { className: type }, bar, time(seconds))]; }));
}
function prepare(list, companies) {
  people = {}; cells = []; $('companies').classList.remove('ready');
  $('companies').replaceChildren(...companies.map(([no, name]) => {
    const button = el('button', { textContent: name, disabled: true }), mail = el('div', { className: 'mail' }), li = el('li', {}, button, mail, el('small'));
    mail.setAttribute('aria-hidden', 'true'); people[no] = { places: [], li, mail, button }; button.onclick = () => open(people[no].places[0], true); return li;
  }));
  list.forEach((no, place) => { const cell = el('i'); cell.dataset.place = place; cells[place] = cell; people[no].places.push(place); people[no].mail.append(cell); });
}
function clearDraft(text) {
  current = -1; document.querySelector('#companies .chosen')?.classList.remove('chosen'); $('previous').disabled = $('next').disabled = true;
  $('draft-title').textContent = 'Open a draft'; $('letter').replaceChildren(el('p', { className: 'empty', textContent: text }));
}
function open(place, scroll) {
  cells[current]?.classList.remove('open'); document.querySelector('#companies .chosen')?.classList.remove('chosen');
  current = place; cells[place].classList.add('open'); people[rows[place][0]].li.classList.add('chosen');
  for (const p of Object.values(people)) p.button.setAttribute('aria-pressed', p === people[rows[place][0]]);
  const draft = JSON.parse(python.runPython(`run.read(${place})`)), { places } = people[rows[place][0]], at = places.indexOf(place);
  $('draft-title').textContent = draft.reason ? 'No draft was made' : 'The finished draft'; $('previous').disabled = at === 0; $('next').disabled = at === places.length - 1;
  const facts = [['To', draft.to], ['Works at', draft.company], ...(draft.subject ? [['Subject', draft.subject]] : [])];
  const parts = [el('dl', {}, ...facts.flatMap(([a, b]) => [el('dt', { textContent: a }), el('dd', { textContent: b })]))];
  if (draft.reason) parts.push(el('p', { className: 'stopped', textContent: `A person has to look at this: ${draft.reason}.` }));
  else {
    // The file is made when it is asked for. Its address lasts as long as the page, so an open PDF can be loaded again.
    const link = (code, type, text, name) => {
      const button = el('button', { type: 'button', textContent: text });
      let url;
      button.onclick = () => {
        if (!url) { const data = python.runPython(`run.${code}(${place})`), bytes = data.toJs(); data.destroy(); url = URL.createObjectURL(new Blob([bytes], { type })); }
        el('a', { href: url, rel: 'noopener', ...(name ? { download: name } : { target: '_blank' }) }).click();
      };
      return button;
    };
    parts.push(el('p', { className: 'text', textContent: draft.body.trim() }), el('p', { className: 'file', textContent: `Attached: ${draft.file}` }),
      el('div', { className: 'pdf' }, ...draft.notice.map(line => el('p', { textContent: line, className: line === `Company: ${draft.company}` ? 'name' : '' }))),
      el('div', { className: 'links' }, link('pdf', 'application/pdf', 'Open the PDF'), link('eml', 'message/rfc822', 'Save the email file', draft.draft)));
  }
  $('letter').replaceChildren(...parts);
  if (scroll && matchMedia('(max-width:1000px)').matches) $('draft').scrollIntoView({ behavior: 'smooth' });
}
async function make() {
  const tricks = [...document.querySelectorAll('#tricks input:checked')].map(e => e.value);
  $('run').disabled = $('tricks').disabled = true; clearDraft('The drafts are being made.'); $('companies').classList.remove('ready'); cells.forEach(c => { c.className = ''; });
  Object.values(people).forEach(p => { p.li.classList.remove('bad'); p.li.querySelector('small').textContent = ''; p.button.disabled = true; });
  // Only text goes to Python, so there are no objects to clean up afterwards.
  python.globals.set('tricks', JSON.stringify(tricks)); python.runPython('if run: run.close()\nrun = None\nrun = Run(json.loads(tricks))');
  say('Making the drafts', 'The real Python program is working in your browser.'); await nextFrame();
  // Counts the time Python works, and not the time the browser takes to draw the page.
  let worked = 0;
  const timed = code => { const start = performance.now(), answer = python.runPython(code); worked += (performance.now() - start) / 1000; $('clock').textContent = `${worked.toFixed(1)} s`; return answer; };
  rows = JSON.parse(timed('run.check()'));
  for (let n = 0; n < rows.length; n += STEP) {
    timed(`run.make(${n}, ${n + STEP})`);
    rows.slice(n, n + STEP).forEach(([, reason], i) => { cells[n + i].className = reason ? 'stop' : 'made'; });
    await nextFrame();
  }
  say('Opening every draft again', 'Does the PDF inside belong to the person’s company?'); await nextFrame(); await nextFrame();
  const right = python.runPython('run.count_right()'), made = rows.filter(r => !r[1]).length, stopped = rows.length - made;
  // Only a run with all 1,000 drafts can be compared with 1,000 emails by hand.
  if (!stopped) took = worked;
  const used = `Python worked for ${worked.toFixed(1)} seconds.`;
  if (right !== made) say('Something is wrong', `Only ${number(right)} of ${number(made)} drafts have the right PDF.`);
  else if (stopped) say(`${number(made)} drafts made, ${stopped} stopped`, `No draft has the wrong PDF. The page opened all of them again to check. ${used}`);
  else say('All 1,000 have the right PDF', `The page opened every draft again to check. ${used}`);
  for (const p of Object.values(people)) {
    const why = [...new Set(p.places.map(n => rows[n][1]).filter(Boolean))], count = p.places.filter(n => rows[n][1]).length; p.button.disabled = false;
    if (why.length) { p.li.classList.add('bad'); p.li.querySelector('small').textContent = `${count === p.places.length ? `All ${count}` : count} stopped: ${why.join(', ')}`; }
  }
  $('companies').classList.add('ready'); bars();
  const bad = rows.findIndex(r => r[1]); open(bad >= 0 ? bad : 0);
  $('run').disabled = $('tricks').disabled = false; $('run').textContent = 'Make them again';
}

const failed = () => { say('Python could not start here', 'Try another browser, or see the program on GitHub.'); };
const slow = setTimeout(() => say('Python is still starting', 'This takes longer than usual. It may be a slow connection.'), 30000);
try {
  measured = await (await fetch('measured.json')).json();
  $('measured').textContent = `On my own PC, the whole program takes ${measured.seconds.small} seconds with these small PDFs, and ${measured.seconds.larger} seconds when each PDF is ${measured.larger_kb} kB. That is the middle one of five runs, and it includes starting Python. The clock at the top shows the time in your browser.`;
  $('pace').oninput = bars; bars();
  const { loadPyodide } = await import('./pyodide/pyodide.mjs');
  python = await loadPyodide({ indexURL: './pyodide/' });
  const answer = await fetch('program.zip'); if (!answer.ok) throw new Error(answer.status);
  python.unpackArchive(await answer.arrayBuffer(), 'zip', { extractDir: '/app' });
  python.runPython("import sys, csv, json; sys.path.insert(0, '/app')\nfrom demo_site.playground import Run, DATA, companies\nrun = None");
  const list = JSON.parse(python.runPython("with (DATA / 'recipients-1000.csv').open(encoding='utf-8') as f: numbers = json.dumps([r['company_no'] for r in csv.DictReader(f)])\nnumbers"));
  prepare(list, JSON.parse(python.runPython('companies()')));
  $('companies').onclick = e => { const place = e.target.dataset?.place; if (place && $('companies').classList.contains('ready')) open(Number(place), true); };
  const move = by => { const { places } = people[rows[current][0]]; open(places[places.indexOf(current) + by]); };
  $('previous').onclick = () => move(-1); $('next').onclick = () => move(1);
  const safe = () => make().catch(error => { console.error(error); say('The run stopped', 'Load the page again to try once more.'); });
  $('run').onclick = safe;
  document.querySelectorAll('#tricks input').forEach(e => { e.onchange = () => { $('run').textContent = 'Make 1,000 drafts'; }; });
  clearTimeout(slow); say('1,000 people and 20 PDFs are ready', 'Press the button, and watch the clock.'); $('run').disabled = false;
} catch (error) { clearTimeout(slow); console.error(error); failed(); }
