"""Narration with word timestamps (ElevenLabs): python tts.py [voice_id] [speed]
Reads the text under '## Script' in the project's SCRIPT.md; writes voice/voice.mp3 + voice/words.json.
Needs ELEVENLABS_API_KEY (environment or the project's .env).  Default voice: Liam (light, friendly)."""
import base64, json, os, sys, urllib.request
from paths import p, env_key

DEFAULT_VOICE = "TX3LPaxmHKxFdv7VOQHJ"     # Liam; Brian nPczCjzI2devNBz1zQrb is deeper


def script_text():
    s = open(p("SCRIPT.md"), encoding="utf-8").read().split("## Script", 1)[1].split("\n## ", 1)[0]
    return " ".join(l.strip() for l in s.strip().splitlines() if l.strip())


def main(voice=DEFAULT_VOICE, speed=1.1):
    os.makedirs(p("voice"), exist_ok=True)
    body = json.dumps({"text": script_text(), "model_id": "eleven_multilingual_v2",
                       "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "style": 0.3, "speed": speed}}).encode()
    req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128",
                                 data=body, headers={"xi-api-key": env_key(), "Content-Type": "application/json"})
    res = json.load(urllib.request.urlopen(req, timeout=180))
    open(p("voice", "voice.mp3"), "wb").write(base64.b64decode(res["audio_base64"]))
    al = res["alignment"]; words, cur = [], ""
    for c, a, b in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if c.isspace():
            if cur:
                words.append({"w": cur, "s": round(start, 3), "e": round(end, 3)}); cur = ""
            continue
        if not cur:
            start = a
        cur += c; end = b
    if cur:
        words.append({"w": cur, "s": round(start, 3), "e": round(end, 3)})
    json.dump(words, open(p("voice", "words.json"), "w"), indent=1)
    print(len(words), "words, ends at", words[-1]["e"], "s")


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0] if a else DEFAULT_VOICE, float(a[1]) if len(a) > 1 else 1.1)
