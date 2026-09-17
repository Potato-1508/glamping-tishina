#!/usr/bin/env python3
"""Генерация фотографического изображения через Nous inference API (gemini-3-pro-image).
Размер 16:9, сохранение PNG + конвертация в WebP."""
import re, json, base64, sys, os, time, urllib.request, urllib.error

CFG = '/root/.hermes/profiles/ilya/config.yaml'
BASE = "https://inference-api.nousresearch.com/v1"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"

PROMPT = (
    "Professional photorealistic photograph, 16:9 landscape composition. "
    "A young couple — a man and a woman in their late twenties — relaxing together in a round wooden "
    "wood-fired hot tub (traditional cedar hot tub, банный чан) placed on a wooden deck platform beside "
    "a calm river in a pine forest at golden sunset twilight. The couple sits comfortably in the steaming "
    "hot water, only their heads and shoulders visible above the dark water surface; the woman leans her "
    "head gently on the man's shoulder, both smiling softly with relaxed, blissful expressions, eyes "
    "half-closed in contentment. Soft steam rises from the water, glowing warmly in the golden-orange "
    "light of the setting sun. Behind them tall pine and birch trees form dark silhouettes against a warm "
    "gradient sky — deep amber and orange at the horizon melting into soft violet-blue dusk above. The "
    "river surface reflects the sunset colors with gentle ripples. A small wood-fired stove beside the "
    "tub emits a subtle warm glow, and a few string lights with warm bokeh sparkle in the background. "
    "Wild grass and riverbank plants frame the foreground, slightly out of focus. Natural warm lighting, "
    "golden hour glow, shallow depth of field, shot on a full-frame professional camera, 85mm lens, "
    "f/2.8, realistic skin tones, cozy luxury glamping atmosphere, high dynamic range, ultra-detailed, "
    "cinematic yet natural, no text, no watermark, no logos."
)

def get_key():
    cfg = open(CFG).read()
    m = re.search(r'api_key:\s*(\S+)', cfg)
    if not m:
        raise RuntimeError("api_key not found in " + CFG)
    return m.group(1)

def generate(prompt, out_path, size, max_retries=4):
    key = get_key()
    payload = {
        "model": "google/gemini-3-pro-image",
        "messages": [{"role": "user", "content": prompt}],
        "include_reasoning": False,
        "modalities": ["image"],
        "size": size,
        "reasoning": {"effort": "minimal"},
        "max_tokens": 8000,
    }
    last = None
    for attempt in range(max_retries):
        req = urllib.request.Request(BASE + "/chat/completions",
            data=json.dumps(payload).encode(), method="POST",
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": UA})
        try:
            r = urllib.request.urlopen(req, timeout=600)
            d = json.loads(r.read())
            msg = d["choices"][0]["message"]
            imgs = msg.get("images")
            if imgs and isinstance(imgs, list) and imgs:
                url = imgs[0].get("image_url", {}).get("url", "")
                if url.startswith("data:image"):
                    b64 = url.split(",", 1)[1]
                    data = base64.b64decode(b64)
                    os.makedirs(os.path.dirname(out_path), exist_ok=True)
                    with open(out_path, "wb") as f:
                        f.write(data)
                    u = d.get("usage", {})
                    return {"ok": True, "path": out_path, "bytes": len(data),
                            "size": size, "cost": u.get("cost"),
                            "image_tokens": u.get("completion_tokens_details", {}).get("image_tokens")}
            err = d["choices"][0].get("error")
            if err:
                last = f"api_error: {err.get('code')} {err.get('message')}"
                if err.get("code") == 429:
                    time.sleep(20 * (attempt + 1))
                    continue
                return {"ok": False, "error": last, "finish_reason": d["choices"][0].get("finish_reason")}
            return {"ok": False, "finish_reason": d["choices"][0].get("finish_reason"), "msg_keys": list(msg.keys())}
        except urllib.error.HTTPError as e:
            body = e.read().decode()[:300]
            last = f"HTTP {e.code}: {body}"
            if e.code in (429, 500, 502, 503):
                time.sleep(20 * (attempt + 1))
                continue
            return {"ok": False, "error": last}
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
            time.sleep(5)
    return {"ok": False, "error": last}

if __name__ == "__main__":
    out_png = "/root/glamping-site/img/chan_couple.png"
    sizes = ["1536x864", "1344x768", "1024x576"]
    result = None
    for sz in sizes:
        print(f"Trying size {sz} ...", flush=True)
        result = generate(PROMPT, out_png, sz)
        print(json.dumps(result, ensure_ascii=False)[:500], flush=True)
        if result.get("ok"):
            break
    print("FINAL:", json.dumps(result, ensure_ascii=False))
