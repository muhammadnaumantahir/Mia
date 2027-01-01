import { test } from "node:test";
import assert from "node:assert/strict";
import { compose, run } from "../frontend/src/sps/evolution/composition.ts";
import { operations as ops } from "../frontend/src/sps/evolution/text.ts";

test("shortest match and Unicode reuse", () => {
  const steps = compose(ops, [
    { input: "Hello World", expected: "HELLO-WORLD" },
    { input: "Mia Core", expected: "MIA-CORE" },
  ]);
  assert.deepEqual(steps, ["Slug", "Uppercase"]);
  assert.equal(run(ops, steps, "  شہر Lahore "), "شہر-LAHORE");
});
test("compose cleanup without changing line order unless required", () => {
  const steps = compose(ops, [
    { input: " b\na\nb", expected: "a\nb" },
    { input: " y\nx\ny", expected: "x\ny" },
  ]);
  assert.equal(steps.length, 3);
  assert.equal(run(ops, steps, " z\nc\nd\nc"), "c\nd\nz");
});
test("invalid operations and bounds", () => {
  for (const steps of [
    [],
    ["constructor"],
    ["__proto__"],
    Array(5).fill("Slug"),
  ])
    assert.throws(() => run(ops, steps, "x"));
  const a = { input: "x", expected: "!" };
  assert.throws(() => compose(ops, [a, a]), /different/);
  assert.throws(
    () => compose(ops, [a, { input: "z", expected: "!" }]),
    /No matching/,
  );
});
