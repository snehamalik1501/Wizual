const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const context = {};
vm.runInNewContext(fs.readFileSync(require.resolve("../grounding.js"), "utf8"), context);
const g = context.DiagramGrounding;
const source = {chunk_id:"book:4", page_number:7, text:"Roots absorb water from the soil."};
const good = {id:source.chunk_id, quote:"Roots absorb water", text:"Roots take up water."};
const answer = claims => g.validate(JSON.stringify({observation:"A plant", claims}), [source], true);

test("source cards use stored pages and deduplicate repeated citations", () => {
  const out = answer([{...good, page_number:900}, good]);
  assert.equal(out.sources.length, 1);
  assert.equal(out.sources[0].page_number, 7);
  assert.match(out.answer, /Textbook \[1\]/);
});
test("unrecognized IDs, incorrect quotes and missing evidence produce no citations", () => {
  for (const claims of [[], [{...good,id:"other:4"}], [{...good,quote:"unrelated invented words"}]]) {
    const out = answer(claims);
    assert.equal(out.sources.length, 0);
    assert.doesNotMatch(out.answer, /Textbook/);
    assert.match(out.answer, /verify/);
  }
});
test("invalid response differs from missing evidence", () => {
  assert.throws(() => g.validate("invalid", [], true), /unreadable/);
});
test("follow-up queries use relevant diagram labels and prior question", () => {
  const query = g.query("What about roots?", {labels:["Plant roots","Leaf"]}, [{question:"Water uptake"}]);
  assert.match(query, /Plant roots/);
  assert.match(query, /Water uptake/);
  assert.doesNotMatch(query, /Leaf/);
});
