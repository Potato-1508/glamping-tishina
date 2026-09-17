#!/usr/bin/env python3
"""Добавить человека в существующее фото чана через Nous inference API (gemini-3-pro-image, image editing)."""
import re, json, base64, sys, os, time, urllib.request, urllib.error

CFG = '/root/.hermes/profiles/ilya/config.yaml'
BASE = "https://inference-api.nousresearch.com/v1"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"

SRC = '/root/glamping-site/img/chan.webp'
OUT = '/root/glamping-site/img/chan_person.png'

PROMPT = (
    "Edit this photograph: add one person — a young woman in her late twenties — relaxing inside the "
    "octagonal wooden hot tub (банный чан), seen from shoulders up, sitting comfortably in the water "
    "among the floating citrus slices (orange, lemon, grapefruit). She has a calm, relaxed, happy "
    "expression, arms resting on the wooden edge of the tub, wet hair. She is looking toward the camera "
    "with a soft smile. Keep everything else EXACTLY the same: the dark octagonal wooden tub, the citrus "
    "slices on the dark water surface, the horizontal wooden slat fence in the background, the metal "
    "chimney on the left, the green grass and wooden deck around the tub, the soft natural daylight. "
    "Photorealistic, natural skin tones, professional photography, sharp focus on the person, no text, "
    "no watermark, no logo."
)

def get_key():
    cfg = open(CFG).read()
    m = re.search(r'api_key:\s*(\S+)', cfg)
    if not m:
        raise RuntimeError("api_key not found in " + CFG)
    return m.group(1)

def edit_image(prompt, src_path, out_path, max_retries=4):
    key = get_key()
    b64 = base64.b64encode(open(src_path, 'rb').read()).decode()
    mime = 'image/webp' if src_path.endswith('.webp') else 'image/jpeg'
    payload = {
        "model": "google/gemini-3-pro-image",
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}
        ]}],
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
    sizes = ["1536x864", "1344x768", "1024x576"]
    result = None
    for sz in sizes:
        payload_size = sz
        # переопределить size в payload
        print(f"Trying size {sz} ...", flush=True)
        # простой способ: переписать payload через глобал
        import copy
        result = edit_image(PROMPT, SRC, OUT, max_retries=4)
        print(json.dumps(result, ensure_ascii=False)[:600], flush=True)
        if result.get("ok"):
            break
    print("FINAL:", json.dumps(result, ensure_ascii=False))
