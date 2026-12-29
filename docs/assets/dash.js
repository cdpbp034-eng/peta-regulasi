// Tiny stand-in for the dashboard runtime the page was first written for: named datasets, computed
// values (calc) and redrawable elements ([data-draw]). Data comes from the JSON files the robot writes.
window.dash = (() => {
  const src = { regulasi: { status: 'loading', data: [] }, meta: { status: 'loading', data: null } };
  const calcs = {}, draws = {};
  const data = (id) => {
    const c = calcs[id];
    if (!c) return src[id] || { status: 'missing', data: [] };
    const ins = c.inputs.map(data);
    const bad = ins.find((x) => x.status !== 'ok');
    if (bad) return { status: bad.status, data: null };
    if (c.cache === undefined) c.cache = c.fn(...ins.map((x) => x.data));
    return { status: 'ok', data: c.cache };
  };
  const run = (name) => document.querySelectorAll(`[data-draw="${name}"]`).forEach((el) => {
    try { draws[name](el); } catch (e) { console.error('draw', name, e); }
  });
  const all = () => Object.keys(draws).forEach(run);
  const load = (id, url) => fetch(url, { cache: 'no-cache' }).then((r) => {
    if (!r.ok) throw new Error(r.status);
    return r.json();
  }).then((d) => { src[id] = { status: 'ok', data: d }; }).catch((e) => {
    console.error(url, e); src[id] = { status: 'error', data: id === 'meta' ? null : [] };
  }).finally(() => { Object.values(calcs).forEach((c) => { c.cache = undefined; }); all(); });
  let t;
  return {
    data,
    calc: (id, o) => { calcs[id] = o; },
    draw: (name, fn) => { if (fn) draws[name] = fn; else run(name); },
    onData: () => {},
    params: () => ({}),
    setParams: () => {},
    colors: ['#0a2a6b', '#0064ff'],
    start() {
      all();
      load('regulasi', 'data/regulasi.json');
      load('meta', 'data/meta.json');
      addEventListener('resize', () => { clearTimeout(t); t = setTimeout(all, 150); });
    },
  };
})();
