import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { resolveDataRoot } from "./launch.mjs";

const manifest = JSON.parse(readFileSync(new URL("openclaw.plugin.json", import.meta.url)));

test("managed OpenClaw profiles resolve to distinct roots outside install directories", () => {
  assert.equal(resolveDataRoot("/profiles/one/extensions/aipcs-openclaw"), "/profiles/one/aipcs-openclaw");
  assert.equal(resolveDataRoot("/profiles/two/extensions/aipcs-openclaw"), "/profiles/two/aipcs-openclaw");
});

test("unknown layouts and relative overrides fail closed", () => {
  assert.throws(() => resolveDataRoot("/checkout/integrations/openclaw"), /managed OpenClaw install/);
  assert.throws(() => resolveDataRoot("/profiles/one/extensions/not-this-plugin"), /managed OpenClaw install/);
  assert.throws(() => resolveDataRoot("/checkout/integrations/openclaw", "relative"), /must be absolute/);
  assert.equal(resolveDataRoot("/checkout/integrations/openclaw", "/private/test-memory"), "/private/test-memory");
});

test("Memory catalogue category is not a memory slot or automatic capture hook", () => {
  assert.deepEqual(manifest.categories, ["memory"]);
  assert.equal(manifest.kind, undefined);
  assert.deepEqual(manifest.mcpServers, {
    "aipcs-structured": { transport: "stdio", command: "node", args: ["./launch.mjs"] },
  });
});
