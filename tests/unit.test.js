// Unit tests: run with `node --test tests/`
// Loads the app's script from index.html and checks the question banks,
// diagram rendering and the non-repeating question draw.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');

const html = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
const js = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
const pre = js.slice(js.indexOf('const BLUE'), js.indexOf('// Each item'));
const bankSrc = js.match(/const BANK=(\{[\s\S]*?\n\]\});/)[1];
const fnSrc = js.slice(js.indexOf('const LABEL='), js.indexOf('const $=id'));
const shuffleSrc = js.match(/const shuffle=.*?;\n/)[0];
// eslint-disable-next-line no-eval
const { DG, SCN, BANK, LABEL, NEXT, nextBatch, shuffle } = (0, eval)(
  pre + ';' + fnSrc + ';' + shuffleSrc + ';({DG,SCN,BANK:(' + bankSrc + '),LABEL,NEXT,nextBatch,shuffle})'
);

const MIN = { easy: 54, medium: 34, hard: 183, situations: 200 };

test('script parses', () => { assert.doesNotThrow(() => new Function(js)); });

for (const [lvl, min] of Object.entries(MIN)) {
  test(`${lvl}: has at least ${min} questions`, () => assert.ok(BANK[lvl].length >= min, BANK[lvl].length));
  test(`${lvl}: every question has text, 4 distinct answers and an explanation`, () => {
    for (const x of BANK[lvl]) {
      assert.ok(x.q && x.q.length > 5, 'q');
      assert.strictEqual(x.a.length, 4, x.q);
      assert.strictEqual(new Set(x.a).size, 4, x.q);
      assert.ok(x.a.every(a => typeof a === 'string' && a.trim().length > 0), x.q);
      assert.ok(x.e && x.e.length > 5, 'explanation: ' + x.q);
    }
  });
  test(`${lvl}: no duplicate questions`, () => {
    const qs = BANK[lvl].map(x => x.q);
    assert.strictEqual(new Set(qs).size, qs.length);
  });
}

test('every level has at least 20 questions (one full session)', () => {
  for (const l of Object.keys(BANK)) assert.ok(BANK[l].length >= 20, l);
});

test('every named diagram exists and renders clean SVG', () => {
  for (const l of Object.keys(BANK)) for (const x of BANK[l]) if (x.d) assert.ok(DG[x.d], 'missing diagram ' + x.d);
  for (const [k, f] of Object.entries(DG)) {
    const v = f();
    assert.ok(v.startsWith('<svg'), k);
    assert.ok(!/undefined|NaN/.test(v), 'bad svg ' + k);
  }
});

test('every situation has a scene that renders clean SVG', () => {
  BANK.situations.forEach((x, i) => {
    assert.ok(x.k && Array.isArray(x.i), 'scene spec #' + i);
    const v = SCN(x);
    assert.ok(v.startsWith('<svg'), '#' + i);
    assert.ok(!/undefined|NaN/.test(v), 'bad scene #' + i + ' ' + x.q);
  });
});

test('level labels and next-level chain', () => {
  assert.deepStrictEqual(Object.keys(LABEL).sort(), Object.keys(BANK).sort());
  assert.strictEqual(NEXT.easy, 'medium');
  assert.strictEqual(NEXT.medium, 'hard');
  assert.strictEqual(NEXT.hard, 'situations');
  assert.strictEqual(NEXT.situations, undefined, 'Situations is the last level: retake only');
});

test('shuffle keeps all items', () => {
  const a = [...Array(50).keys()];
  const b = shuffle(a);
  assert.strictEqual(b.length, 50);
  assert.deepStrictEqual([...b].sort((x, y) => x - y), a);
  assert.deepStrictEqual(a, [...Array(50).keys()], 'input not mutated');
});

test('nextBatch: 20 unique questions per session', () => {
  const r = nextBatch(undefined, 200, 20, shuffle);
  assert.strictEqual(r.take.length, 20);
  assert.strictEqual(new Set(r.take).size, 20);
  assert.strictEqual(r.rest.length, 180);
});

test('nextBatch: retakes never repeat until the pool is used up (10 x 20 = 200)', () => {
  let q; const seen = new Set();
  for (let s = 0; s < 10; s++) {
    const r = nextBatch(q, 200, 20, shuffle); q = r.rest;
    for (const i of r.take) { assert.ok(!seen.has(i), 'repeat at session ' + s); seen.add(i); }
  }
  assert.strictEqual(seen.size, 200);
});

test('nextBatch: unlimited retakes keep working after the pool runs out', () => {
  let q;
  for (let s = 0; s < 100; s++) {
    const r = nextBatch(q, 54, 20, shuffle); q = r.rest;
    assert.strictEqual(r.take.length, 20, 'session ' + s);
    assert.strictEqual(new Set(r.take).size, 20, 'unique within session ' + s);
    assert.ok(r.take.every(i => i >= 0 && i < 54));
  }
});

test('nextBatch: refill sessions still have no duplicates inside the session', () => {
  // 54 questions: session 3 mixes the 14 left over with fresh ones
  let q;
  for (let s = 0; s < 3; s++) { const r = nextBatch(q, 54, 20, shuffle); q = r.rest; assert.strictEqual(new Set(r.take).size, 20); }
});
