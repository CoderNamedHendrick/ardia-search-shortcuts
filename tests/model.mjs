import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const source = readFileSync(new URL('../ardia-search/model.ts', import.meta.url));
const { candidate, fields, discover, change } = await import('data:text/javascript;base64,' + source.toString('base64'));
const input = {name:'Example', keyword:'ex', url:'https://example.org/search?q=%s'};

test('strip private parameters and terms', () => {
  assert.equal(candidate('https://www.example.org/search?q=private&token=abc#fragment').url, 'https://www.example.org/search?q=%s');
  assert.equal(candidate('https://example.org/search/private').url,'https://example.org/search/%s');
  for (const url of ['https://example.org/account/me?q=a','https://name@example.org/?q=x','http://localhost:8000/?q=a','https://example.org/?s=t&q=x']) assert.equal(candidate(url), undefined);
});
test('scan pages, discard clipped results, keep most common template', async () => {
  const pages = [{items:[{url:'https://example.org/?s=t'},{url:'https://other.org/?q=x',clipped:true}],nextOffset:2},
    {items:[{url:'https://example.org/search?q=a'},{url:'https://example.org/search?q=b'}]}];
  const result = await discover(async () => pages.shift());
  assert.deepEqual(result.map(x=>x.url), [input.url]);
});
test('validate search templates', () => {
  for (const url of ['javascript:%s','https://%s.org/','https://example.org/?q=%s%s','https://x@example.org/?q=%s']) assert.throws(()=>fields({...input,url}));
  assert.equal(fields({...input,url:'https://example.org/?q={query}'}).url,'https://example.org/?q=%s');
});
test('native add, duplicate protection, stale edit, default protection and removal', async () => {
  const owned = {};
  let rows = [];
  const call = async (method, data) => {
    if (method === 'search.engines') return rows;
    if (method === 'search.add') return rows[0] = {...data,id:'test',custom:true};
    if (method === 'search.update') return rows[0] = {...rows[0],...data};
    if (method === 'search.remove') rows = [];
  };
  await change(call,owned,'add',input);
  assert.ok(owned.test);
  await assert.rejects(change(call,owned,'add',{...input,keyword:'EX'}));
  await assert.rejects(change(call,{},'remove',null,rows[0]));
  const old = rows[0];
  await change(call,owned,'edit',{...input,name:'Changed'},old);
  await assert.rejects(change(call,owned,'remove',null,old));
  rows[0].default = true;
  await assert.rejects(change(call,owned,'remove',null,rows[0]));
  rows[0].default = false;
  await change(call,owned,'remove',null,rows[0]);
  assert.deepEqual(owned, {});
  assert.equal(rows.length,0);
});
