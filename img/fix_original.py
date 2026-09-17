#!/usr/bin/env python3
"""ИИ-редактирование от ОРИГИНАЛА: убрать всю тень фотографа (голова+плечи+телефон) целиком."""
import re, json, base64, sys, os, time, urllib.request, urllib.error

CFG = '/root/.hermes/profiles/ilya/config.yaml'
BASE = "https://inference-api.nousresearch.com/v1"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"

SRC = '/root/.hermes/profiles/ilya/image_cache/img_5599145c29c1.jpg'
OUT = '/root/glamping-site/img/photo_clean.png'

PROMPT = (
    "Retouching task on this photograph of a woman standing on a sunny paved plaza.\n"
    "On the paving stones in the BOTTOM-LEFT part of the frame there are TWO unwanted shadows cast by "
    "the photographer, and you must remove BOTH of them completely:\n"
    "1) A large dark shadow of the photographer's head and shoulders (a big rounded dark blob on the "
    "ground in the lower-left corner).\n"
    "2) A narrow, sharp, vertical dark stripe next to it — the shadow of the phone held in the "
    "photographer's hand. This thin vertical sliver starts around the level of the woman's shorts/hip "
    "and runs straight down toward the bottom edge of the photo, just to the LEFT of the woman's legs.\n"
    "Remove both shadows entirely and restore the paving stones beneath them: the tiles must look clean, "
    "uniform, naturally lit, with the same gray stone texture, seams and brightness as the surrounding "
    "tiles. No blur, no smudge, no visible patch, no gradient, no leftover dark pixels.\n"
    "Do NOT change anything else: keep the woman, her pose, her clothes, her own natural body shadow "
    "(which falls to the left of her legs and is WIDER and softer), the background buildings, trees, "
    "sky, and all other tiles exactly as they are. Photorealistic, seamless, invisible retouch, preserve "
    "film grain. No text, no watermark."
)

def get_key():
    cfg = open(CFG).read()
    m = re.search(r'api_key:\s*(\S+)', cfg)
    if not m:
        raise RuntimeError("api_key not found in " + CFG)
    return m.group(1)

def edit(prompt, src_path, out_path, max_retries=4):
    key = get_key()
    ext = src_path.rsplit('.', 1)[-1].lower()
    mime = 'image/webp' if ext == 'webp' else ('image/png' if ext == 'png' else 'image/jpeg')
    b64 = base64.b64encode(open(src_path, 'rb').read()).decode()
    content = [
        {"type": "text", "text": prompt},
        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}
    ]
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
    print("AI retouch from original: removing ALL photographer shadows...", flush=True)
    result = edit(PROMPT, SRC, OUT)
    print("FINAL:", json.dumps(result, ensure_ascii=False))
