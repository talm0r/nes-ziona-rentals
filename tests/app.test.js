'use strict';
const assert = require('node:assert/strict');
const {test} = require('node:test');
const {safeHttps, phoneHref, validRow, dateKey, selectRows} = require('../app.js');
const base = {id:'yad2:A', source:'yad2', rooms:3, price_ils_month:6100, status:{irrelevant:false, favorite:false}};

test('only absolute HTTPS destinations without credentials', () => {
  assert.equal(safeHttps('https://www.yad2.co.il/realestate/'), 'https://www.yad2.co.il/realestate/');
  for (const bad of ['', 'ftp://example.com/ad', 'http://example.com/ad', '/example', ' https://example.com/', 'https://reader@example.com/ad', 'https://exa mple.com/', {}]) assert.equal(safeHttps(bad),null);
});
test('plain merchant phone format only', () => {
  assert.equal(phoneHref('050-5550100'),'tel:0505550100');
  assert.equal(phoneHref('+972 (50) 555-0100'),'tel:+972505550100');
  for (const bad of ['not listed', '0505550100;ext=9', '123', '0505550100/2', {}]) assert.equal(phoneHref(bad),null);
});
test('typed budget and room constraints, including unknown price', () => {
  assert.equal(validRow({...base,price_ils_month:null}),true);
  assert.equal(validRow({...base,rooms:2.5}),true);
  for (const row of [null,{...base,rooms:'3'}, {...base,price_ils_month:7001},{...base,rooms:4.5}]) assert.equal(validRow(row),false);
});
test('unknown-price choice, max-price choice and irrelevant/favorite filters', () => {
  const rows=[base,{...base,id:'yad2:B',price_ils_month:null,status:{favorite:true}},
    {...base,id:'yad2:C',price_ils_month:5000,status:{irrelevant:true,favorite:true}}];
  assert.deepEqual(selectRows(rows,{price:'unknown',hideIrrelevant:true}).map(x=>x.id),['yad2:B']);
  assert.deepEqual(selectRows(rows,{price:'6000',hideIrrelevant:true}).map(x=>x.id),[]);
  assert.deepEqual(selectRows(rows,{price:'6000',hideIrrelevant:false}).map(x=>x.id),['yad2:C']);
  assert.deepEqual(selectRows(rows,{favoritesOnly:true,hideIrrelevant:true}).map(x=>x.id),['yad2:B']);
});
test('missing posted date falls back to first-seen date', () => {
  const a={...base,posted_date:'2026-12-18'}, b={...base,id:'yad2:B',first_seen:'2026-12-19'};
  assert.equal(dateKey(b),'2026-12-19');
  assert.deepEqual(selectRows([a,b],{sort:'date'}).map(x=>x.id),['yad2:B','yad2:A']);
});
