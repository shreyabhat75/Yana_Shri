import { test } from "node:test";
import assert from "node:assert/strict";
import { resolveApiBase } from "../src/services/apiBase.js";

test("Vercel builds never send requests to the visitor's loopback address", () => {
  for (const url of [undefined, "", "http://127.0.0.1:5000", "http://localhost:5000/"]) {
    assert.equal(resolveApiBase(url, "yanashri.vercel.app"), "https://yanashri-backend.onrender.com");
  }
  assert.equal(resolveApiBase("https://custom.example/", "preview.vercel.app"), "https://custom.example");
});

test("Docker can use the same origin and local development can use port 5000", () => {
  assert.equal(resolveApiBase("", "localhost"), "");
  assert.equal(resolveApiBase(undefined, "localhost"), "http://127.0.0.1:5000");
  assert.equal(resolveApiBase("http://127.0.0.1:5000", "192.168.1.2"), "http://192.168.1.2:5000");
  assert.equal(resolveApiBase("", "192.168.1.2"), "");
});
