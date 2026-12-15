import assert from "node:assert/strict";
import test from "node:test";
import worker from "../src/index.mjs";

const origin = "https://douglasherzog.github.io";
const env = () => ({
  ALLOWED_ORIGIN: origin,
  ELEVENLABS_API_KEY: "test-secret",
  ELEVENLABS_VOICE_ID: "test-voice",
  TTS_LIMITER: { limit: async () => ({ success: true }) },
});

function post(text, headers = {}) {
  return new Request("https://audio.example/tts", {
    method: "POST",
    headers: {
      Origin: origin,
      "Content-Type": "application/json",
      "CF-Connecting-IP": "192.0.2.1",
      ...headers,
    },
    body: JSON.stringify({ text }),
  });
}

test("allows only the configured site origin", async () => {
  const response = await worker.fetch(
    new Request("https://audio.example/tts", {
      method: "POST",
      headers: { Origin: "https://attacker.example", "Content-Type": "application/json" },
      body: JSON.stringify({ text: "Gol!" }),
    }),
    env(),
  );
  assert.equal(response.status, 403);
});

test("rejects malformed or oversized speech before calling ElevenLabs", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => {
    throw new Error("provider should not be called");
  };
  try {
    const invalid = await worker.fetch(post("   "), env());
    const oversized = await worker.fetch(post("x".repeat(601)), env());
    assert.equal(invalid.status, 400);
    assert.equal(oversized.status, 400);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("enforces the rate limit before calling ElevenLabs", async () => {
  const config = env();
  config.TTS_LIMITER.limit = async ({ key }) => {
    assert.equal(key, "192.0.2.1");
    return { success: false };
  };
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => {
    throw new Error("provider should not be called");
  };
  try {
    const response = await worker.fetch(post("Gooool!"), config);
    assert.equal(response.status, 429);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("proxies generated audio without exposing provider credentials", async () => {
  const originalFetch = globalThis.fetch;
  let upstreamRequest;
  globalThis.fetch = async (url, options) => {
    upstreamRequest = { url: String(url), options };
    return new Response(new Uint8Array([1, 2, 3]), {
      headers: { "Content-Type": "audio/mpeg" },
    });
  };
  try {
    const response = await worker.fetch(post("Que defesaça!"), env());
    assert.equal(response.status, 200);
    assert.equal(response.headers.get("Content-Type"), "audio/mpeg");
    assert.equal(response.headers.get("Access-Control-Allow-Origin"), origin);
    assert.equal(response.headers.get("Cache-Control"), "no-store");
    assert.equal(upstreamRequest.options.headers["xi-api-key"], "test-secret");
    assert.match(upstreamRequest.url, /text-to-speech\/test-voice/);
    assert.equal(JSON.parse(upstreamRequest.options.body).text, "Que defesaça!");
    assert.deepEqual([...new Uint8Array(await response.arrayBuffer())], [1, 2, 3]);
  } finally {
    globalThis.fetch = originalFetch;
  }
});
