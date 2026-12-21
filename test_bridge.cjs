const assert = require("node:assert/strict");
const parse = require("./bridge/feed");
const fs = require("node:fs");
for (const bad of ["", "timestamp,symbol", "{}", '{"symbol":"MES"}']) {
  assert.throws(() => parse(bad, "MNQ", Date.now()));
}
if (process.argv[2]) {
  const raw = fs.readFileSync(process.argv[2], "utf8");
  const bars = parse(raw, "MNQ", Date.now()).rows;
  const text = bars.map((r) => JSON.stringify(r)).join("\n");
  const end = Date.parse(bars.at(-1).timestamp);
  assert.equal(parse(text, "MNQ", end + 60000).current, true);
  assert.equal(parse(text, "MNQ", end + 180000).current, false);
  assert.equal(parse(text, "MNQ", end).rows.length, bars.length - 1);
  assert.throws(() => parse(text, "MES", Date.now()));
  assert.throws(() => parse(text + "\n" + text, "MNQ", Date.now()));
  assert.equal(
    parse(
      text
        .split("\n")
        .slice(-3)
        .filter((_, i) => i !== 1)
        .join("\n"),
      "MNQ",
      end + 60000,
    ).continuous,
    false,
  );
}
