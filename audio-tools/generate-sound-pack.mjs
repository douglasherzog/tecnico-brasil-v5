import { mkdir, writeFile } from "node:fs/promises";
import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(fileURLToPath(new URL("..", import.meta.url)));
const outputDir = resolve(root, "assets/audio");
const apiKey = process.env.ELEVENLABS_API_KEY;
const args = process.argv.slice(2);
const force = args.includes("--force");
const requestedIds = args.filter((arg) => !arg.startsWith("--"));

const sounds = [
  {
    id: "crowd_ambience",
    duration: 20,
    loop: true,
    prompt: "Seamless loop of a large Brazilian football stadium crowd between plays: thousands of distant supporters murmuring, shifting and reacting softly, broad layered open-air ambience, natural human voices but no intelligible words, no chant, no music, no commentary, no close individual voice.",
  },
  {
    id: "crowd_cheer",
    duration: 6,
    prompt: "A sudden, powerful spontaneous goal celebration from a full Brazilian football stadium: many human voices erupt together, clapping and cheering with a rising roar and a natural long tail, varied distance and pitch, no intelligible words, no music, no fireworks.",
  },
  {
    id: "crowd_boo",
    duration: 5,
    prompt: "A large football crowd in Brazil reacts to an unpopular decision with layered disappointed boos, scattered distant whistles and agitated murmurs, realistic open stadium acoustics, no threats, no slurs, no music.",
  },
  {
    id: "crowd_gasp",
    duration: 4,
    prompt: "A football crowd collectively gasps and cries a drawn-out surprised 'oh' as a shot narrowly misses, then releases into excited chatter, realistic layered human voices in a large stadium, no intelligible speech, no music.",
  },
  {
    id: "crowd_applause",
    duration: 6,
    prompt: "A realistic football stadium audience applauds a good play: irregular layers of hand claps from a large crowd, a few distant approving shouts, applause swells and settles naturally, no intelligible words, no music.",
  },
  {
    id: "crowd_heckle",
    duration: 5,
    prompt: "Distant Brazilian football supporters loudly heckle a referee with brief generic calls like 'Ei, juiz!' and 'Vergonha!', mixed voices from the stands, frustrated but nonviolent, no slurs, no threats, no named person, no music.",
  },
  {
    id: "crowd_whistles",
    duration: 4,
    prompt: "Several supporters in a large football crowd produce scattered, irregular high-pitched whistles and boos after a controversial call, distant and layered with stadium ambience, not a referee whistle, no music.",
  },
  {
    id: "referee_whistle",
    duration: 2,
    prompt: "A clear, sharp two-blast referee's whistle on a football pitch, close and dry with a very short stadium reflection, no crowd, no music.",
  },
  {
    id: "crowd_wave",
    duration: 9,
    prompt: "A huge football stadium performs a coordinated ola wave that travels from one side of the stands to the other: successive sections rise, shout and clap in a moving swell, wide spatial movement, realistic crowd voices, no intelligible words, no music.",
  },
  {
    id: "chant_home_a",
    duration: 10,
    loop: true,
    prompt: "An original, loopable Brazilian football supporters' terrace chant with a large mixed crowd singing rhythmic open-vowel 'ô-ô, ê-ô' call and response, stomps and hand claps, warm imperfect human timing, no known club song, no recognizable melody, no copyrighted lyrics, no instruments.",
  },
  {
    id: "chant_home_b",
    duration: 10,
    loop: true,
    prompt: "A second original, loopable Brazilian football terrace chant, distinct from any known song: mixed supporters sing a simple rhythmic 'ei, ei, vamos!' call and response with claps, varied voices and natural crowd timing, no recognizable melody, no copyrighted lyrics, no band instruments.",
  },
  {
    id: "band_loop_a",
    duration: 10,
    loop: true,
    prompt: "Original loopable football supporter band in a Brazilian stadium: surdo bass drum, snare and bright brass play a short upbeat syncopated phrase, imperfect live ensemble timing, no vocals, no recognizable or existing melody, no copyrighted song.",
  },
  {
    id: "band_loop_b",
    duration: 10,
    loop: true,
    prompt: "A distinct original loopable football fanfare from a small Brazilian stadium band: layered trumpets, trombone, snare and hand percussion play a celebratory rhythmic figure, lively outdoor acoustics, no vocals, no known tune, no recognizable melody.",
  },
  {
    id: "band_loop_c",
    duration: 10,
    loop: true,
    prompt: "A third distinct original loopable supporters' band groove at a Brazilian football match: low surdo, tamborim, snare and a few brass stabs in a marching rhythm, loose live performance, no vocals, no existing or recognizable melody.",
  },
  {
    id: "flare_crackle",
    duration: 5,
    prompt: "Distant stadium flare ignites in the stands: a brief hiss followed by a steady fizzy pyrotechnic crackle and a small crowd reaction, outdoor distance, no explosion, no injury, no music.",
  },
  {
    id: "objects_on_pitch",
    duration: 4,
    prompt: "A few lightweight plastic cups and empty bottles land on football grass, make soft hollow thuds and bounce or roll to a stop, followed by a distant referee whistle and crowd murmur, no glass breaking, no person struck, no music.",
  },
  {
    id: "net_rattle",
    duration: 2,
    prompt: "A football hits a taut goal net hard and the net cord rattles with a brief realistic nylon twang, close field-side sound, subtle open stadium ambience, no music.",
  },
  {
    id: "goalpost_hit",
    duration: 2,
    prompt: "A football strikes a metal goalpost with a sharp hollow metallic clang and a short ringing decay, realistic pitch-side recording with subtle outdoor stadium ambience, no music.",
  },
  {
    id: "ball_kick",
    duration: 1,
    prompt: "A close, realistic football boot striking a match ball firmly, short leather thump with a crisp contact transient, natural pitch-side sound, no music.",
  },
];

if (!apiKey) {
  throw new Error("Set ELEVENLABS_API_KEY in the environment before generating audio.");
}
if (requestedIds.some((id) => !sounds.some((sound) => sound.id === id))) {
  throw new Error(`Unknown sound ID. Available IDs: ${sounds.map((sound) => sound.id).join(", ")}`);
}

await mkdir(outputDir, { recursive: true });

const selected = requestedIds.length ? sounds.filter((sound) => requestedIds.includes(sound.id)) : sounds;
for (const sound of selected) {
  const file = `${sound.id}.mp3`;
  const filePath = resolve(outputDir, file);
  if (!force && existsSync(filePath)) {
    console.log(`Keeping existing ${file}`);
    continue;
  }

  console.log(`Generating ${sound.id} (${sound.duration}s)`);
  const response = await fetch("https://api.elevenlabs.io/v1/sound-generation?output_format=mp3_44100_128", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "xi-api-key": apiKey,
    },
    body: JSON.stringify({
      text: sound.prompt,
      model_id: "eleven_text_to_sound_v3",
      duration_seconds: sound.duration,
      loop: !!sound.loop,
      prompt_influence: 0.55,
    }),
  });
  if (!response.ok) {
    const details = await response.text();
    throw new Error(`Sound generation failed for ${sound.id} (${response.status}): ${details.slice(0, 500)}`);
  }

  const bytes = Buffer.from(await response.arrayBuffer());
  if (bytes.length < 1024) throw new Error(`Sound generation returned an unexpectedly small file for ${sound.id}.`);
  await writeFile(filePath, bytes);
}

const available = sounds.filter((sound) => existsSync(resolve(outputDir, `${sound.id}.mp3`)));
const manifest = {
  version: 1,
  sounds: Object.fromEntries(available.map((sound) => [
    sound.id,
    { file: `assets/audio/${sound.id}.mp3`, loop: !!sound.loop },
  ])),
};
await writeFile(resolve(outputDir, "manifest.js"), `window.TB_AUDIO_PACK = ${JSON.stringify(manifest)};\n`);

const attribution = {
  provider: "ElevenLabs Sound Effects API",
  model: "eleven_text_to_sound_v3",
  generatedAt: new Date().toISOString(),
  files: available.map(({ id, prompt }) => ({ id, prompt })),
};
await writeFile(resolve(outputDir, "generation-record.json"), `${JSON.stringify(attribution, null, 2)}\n`);
console.log(`Manifest updated with ${available.length} generated sound(s). Check the provider terms before publishing the pack.`);
