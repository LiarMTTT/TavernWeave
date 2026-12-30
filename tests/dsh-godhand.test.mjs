import assert from "node:assert/strict";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import test from "node:test";

import { apply } from "../host-adapters/dsh/plugin/godhand-host.js";

const owner = { principal: { kind: "owner" }, signal: new AbortController().signal };

function routeTest(name, run) {
  test(name, async () => {
    const previousHome = process.env.DSH_HOME;
    const root = await mkdtemp(path.join(tmpdir(), "tw-dsh-"));
    try {
      process.env.DSH_HOME = root;
      const routes = new Map();
      const ctx = {
        effect: (setup) => setup(),
        get: (name) => ctx[name],
        webServer: { register: (route) => routes.set(route.path, route) },
      };
      apply(ctx, { libraryRoot: root });

      async function request(endpoint, peer, body, expected = 200) {
        const url = "/godhand/" + endpoint;
        const route = routes.get(endpoint.startsWith("library/") ? "/godhand/library" : url);
        let consumed = false;
        const req = {
          url,
          method: body === undefined ? "GET" : "POST",
          headers: { "content-type": "application/json" },
          async *[Symbol.asyncIterator]() {
            consumed = true;
            yield JSON.stringify(body);
          },
        };
        const res = { setHeader() {}, end(chunk) { this.text = String(chunk ?? ""); } };
        await route.handler(req, res, peer);
        assert.equal(res.statusCode, expected, req.method + " " + url + " " + res.text);
        if ([401, 403, 503].includes(expected)) assert.equal(consumed, false, url);
        return res.text ? JSON.parse(res.text) : undefined;
      }

      await run({ root, routes, ctx, request });
    } finally {
      if (previousHome === undefined) delete process.env.DSH_HOME;
      else process.env.DSH_HOME = previousHome;
      await rm(root, { recursive: true, force: true });
    }
  });
}

routeTest("DSH owner can use workspace, projects, cards and MVU without a second admission", async ({ root, ctx, request }) => {
  ctx.connection = { admit() { assert.fail("WebServer already admitted the owner"); } };
  const state = { version: 1, projects: [{ id: "test", root }], activeProjectId: "test" };
  await request("workspace", owner, { state });
  assert.deepEqual((await request("workspace", owner)).state, state);
  const file = { root, path: "card.json" };
  await writeFile(path.join(root, file.path), JSON.stringify({ name: "test", description: "test" }));
  await request("project/scan", owner, { root });
  assert.deepEqual((await request("card/list", owner, { root })).files.map((item) => item.name), [file.path]);
  await request("card/read", owner, file);
  await request("card/inspect", owner, file);
  await writeFile(path.join(root, "schema.json"), JSON.stringify({ content: "const Schema = z.object({});" }));
  await request("mvu/select", owner, { root });
  await request("mvu/inspect", owner, { path: "schema.json" });
});

routeTest("owner can read and save a worldbook with its original version preserved", async ({ root, request }) => {
  const file = { path: "book.json" };
  const original = { entries: [] };
  const updated = { entries: [{ content: "updated" }] };
  await writeFile(path.join(root, file.path), JSON.stringify(original));
  await request("worldbook/select", owner, { root });
  assert.deepEqual((await request("worldbook/read", owner, file)).json, original);
  const { backup } = await request("worldbook/save", owner, { ...file, json: updated });
  assert.deepEqual((await request("worldbook/read", owner, file)).json, updated);
  const { versions } = await request("worldbook/versions", owner, file);
  assert.deepEqual(versions.map((version) => version.path), [backup]);
  assert.deepEqual(JSON.parse(await readFile(backup, "utf8")), original);
});

routeTest("all routes require auth and reject other or expired peers before reading bodies", async ({ routes, ctx, request }) => {
  ctx.connection = { requestRejection() { assert.fail("must not override an explicit peer"); } };
  for (const route of routes.values()) {
    assert.equal(route.auth, "required", route.path);
    const library = route.path === "/godhand/library";
    const endpoint = library ? "library/data.json" : route.path.slice("/godhand/".length);
    for (const peer of [{ principal: { kind: "guest" } }, {}, { ...owner, signal: AbortSignal.abort() }]) {
      await request(endpoint, peer, library ? undefined : {}, 403);
      if (endpoint === "workspace") await request(endpoint, peer, undefined, 403);
    }
  }
});

routeTest("legacy connection decisions are respected and unguarded hosts only serve static data", async ({ root, routes, ctx, request }) => {
  for (const route of routes.values()) {
    if (route.path === "/godhand/library") continue;
    const response = await request(route.path.slice("/godhand/".length), undefined, {}, 503);
    assert.equal(response.code, "connection-unavailable");
  }
  await request("workspace", undefined, undefined, 503);
  await writeFile(path.join(root, "data.json"), "[1]");
  assert.deepEqual(await request("library/data.json"), [1]);
  assert.deepEqual(await request("library/data.json", owner), [1]);
  ctx.connection = { requestRejection: (req) => req.method === "POST" ? 403 : undefined };
  await request("workspace");
  await request("workspace", undefined, { state: {} }, 403);
  ctx.connection.requestRejection = () => 401;
  await request("library/data.json", undefined, undefined, 401);
  await request("workspace", undefined, undefined, 401);
});
