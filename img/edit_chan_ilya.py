#!/usr/bin/env python3
"""Вставить человека (фото Ильи) в чан с цитрусовыми — через Nous inference API (gemini-3-pro-image)."""
import re, json, base64, sys, os, time, urllib.request, urllib.error

CFG = '/root/.hermes/profiles/ilya/config.yaml'
BASE = "https://inference-api.nousresearch.com/v1"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"

SRC_PERSON = '/root/.hermes/profiles/ilya/image_cache/img_f08f1c84382b.jpg'
SRC_TUB = '/root/glamping-site/img/chan.webp'
OUT = '/root/glamping-site/img/chan_ilya.png'

PROMPT = (
    "Two reference photos are attached. Photo 1: a portrait of a specific man (light-brown hair, blue "
    "eyes, light-blue patterned button-down shirt, slight smile). Photo 2: an empty octagonal wooden "
    "hot tub (банный чан) outdoors with citrus slices floating in the water, horizontal wooden slat "
    "fence in the background, metal chimney on the left, green grass around.\n"
    "Task: create a photorealistic image of THIS EXACT MAN from photo 1 sitting in the hot tub from "
    "photo 2. He is inside the tub, seen from the shoulders up, sitting comfortably in the dark water "
    "among the floating citrus slices (orange, lemon, grapefruit). He looks at the camera with a calm, "
    "relaxed, friendly smile, wet hair, arms resting on the wooden edge of the tub. Keep his facial "
    "features, hairstyle and skin tone identical to photo 1. Keep the entire scene identical to photo 2: "
    "the octagonal dark wooden tub, citrus slices on the water surface, wooden slat fence, metal "
    "chimney, green grass, soft natural daylight. Photorealistic, natural skin tones, professional "
    "photography, sharp focus, no text, no watermark, no logo."
)

def get_key():
    cfg = open(CFG).read()
    m = re.search(r'api_key:\s*(\S+)', cfg)
    if not m:
        raise RuntimeError("api_key not found in " + CFG)
    return m.group(1)

def edit(prompt, images, out_path, max_retries=4):
    key = get_key()
    content = [{"type": "text", "text": prompt}]
    for path in images:
        ext = path.rsplit('.', 1)[-1].lower()
        mime = 'image/webp' if ext == 'webp' else ('image/png' if ext == 'png' else 'image/jpeg')
        b64 = base64.b64encode(open(path, 'rb').read()).decode()
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
    payload = {
        "model": "google/gemini-3-pro-image",
        "messages": [{"role": "user", "content": content}],
        "include_reasoning": False,
        "modalities": ["image"],
        "size": "1536x864",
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
                    data = base64.b64decode(url.split(",", 1)[1])
                    os.makedirs(os.path.dirname(out_path), exist_ok=True)
                    with open(out_path, "wb") as f:
                        f.write(data)
                    u = d.get("usage", {})
                    return {"ok": True, "path": out_path, "bytes": len(data),
                            "cost": u.get("cost"),
                            "image_tokens": u.get("completion_tokens_details", {}).get("image_tokens")}
            err = msg.get("error")
            if err:
                last = f"api_error: {err.get('code')} {err.get('message')}"
                if err.get("code") == 429:
                    time.sleep(20 * (attempt + 1))
                    continue
                return {"ok": False, "error": last}
            return {"ok": False, "finish_reason": d["choices"][0].get("finish_reason"), "msg_keys": list(msg.keys())}
        except urllib.error.HTTPError as e:
            body = e.read().decode()[:500]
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
    print("Starting edit with person photo...", flush=True)
    result = edit(PROMPT, [SRC_PERSON, SRC_TUB], OUT)
    print("FINAL:", json.dumps(result, ensure_ascii=False))
