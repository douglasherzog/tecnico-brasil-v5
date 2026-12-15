const json = (body, status, cors = {}) => new Response(JSON.stringify(body), {
  status,
  headers: { "Content-Type": "application/json; charset=utf-8", ...cors },
});

function corsHeaders(origin) {
  return {
    "Access-Control-Allow-Origin": origin,
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Max-Age": "86400",
    "Cache-Control": "no-store",
    Vary: "Origin",
  };
}

export default {
  async fetch(request, env) {
    const origin = request.headers.get("Origin");
    if (!origin || !env.ALLOWED_ORIGIN || origin !== env.ALLOWED_ORIGIN) {
      return new Response("Forbidden", { status: 403 });
    }

    const cors = corsHeaders(origin);
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: cors });
    }

    const url = new URL(request.url);
    if (url.pathname !== "/tts") return json({ error: "Not found" }, 404, cors);
    if (request.method !== "POST") return json({ error: "Method not allowed" }, 405, cors);
    if (!env.ELEVENLABS_API_KEY || !env.ELEVENLABS_VOICE_ID || !env.TTS_LIMITER) {
      return json({ error: "Audio service is not configured" }, 503, cors);
    }
    if (!request.headers.get("Content-Type")?.toLowerCase().includes("application/json")) {
      return json({ error: "Expected application/json" }, 415, cors);
    }

    let payload;
    try {
      payload = await request.json();
    } catch (error) {
      return json({ error: "Invalid JSON body" }, 400, cors);
    }

    const text = typeof payload?.text === "string" ? payload.text.trim() : "";
    if (!text || text.length > 600) {
      return json({ error: "Text must contain between 1 and 600 characters" }, 400, cors);
    }

    const clientIp = request.headers.get("CF-Connecting-IP") || "unknown";
    const { success } = await env.TTS_LIMITER.limit({ key: clientIp });
    if (!success) return json({ error: "Speech rate limit exceeded" }, 429, cors);

    let upstream;
    try {
      upstream = await fetch(
        `https://api.elevenlabs.io/v1/text-to-speech/${encodeURIComponent(env.ELEVENLABS_VOICE_ID)}?output_format=mp3_44100_128`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "xi-api-key": env.ELEVENLABS_API_KEY,
          },
          body: JSON.stringify({
            text,
            model_id: "eleven_v4",
            voice_settings: {
              stability: 0.32,
              similarity_boost: 0.78,
              style: 0.55,
              use_speaker_boost: true,
              speed: 0.98,
            },
          }),
          signal: request.signal,
        },
      );
    } catch (error) {
      console.error("ElevenLabs TTS request failed", error);
      return json({ error: "Speech provider is unavailable" }, 502, cors);
    }

    if (!upstream.ok) {
      console.error("ElevenLabs TTS returned status", upstream.status);
      return json({ error: "Speech provider rejected the request" }, 502, cors);
    }

    return new Response(upstream.body, {
      status: 200,
      headers: {
        ...cors,
        "Content-Type": "audio/mpeg",
        "X-Content-Type-Options": "nosniff",
      },
    });
  },
};
