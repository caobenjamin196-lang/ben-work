"""Dish photos: generated once with Alibaba Wan text-to-image, stored in Firestore, served as static files.

Secrets:
  DASHSCOPE_API_KEY   required to generate (never needed just to show photos)
  DASHSCOPE_BASE_URL  optional, default Beijing "https://dashscope.aliyuncs.com"
                      (international accounts: "https://dashscope-intl.aliyuncs.com")
  DASHSCOPE_IMAGE_MODEL optional, default "wan2.2-t2i-flash"
"""
import base64
import datetime as dt
import hashlib
import io
import json
import pathlib
import threading
import sys
import time

import boot
import requests
from PIL import Image

HERE = pathlib.Path(__file__).parent
RECIPES = json.loads((HERE / "data" / "recipes.json").read_text(encoding="utf-8"))["recipes"]
STATIC = HERE / "static" / "dishes"
COLLECTION = "dish_photos"
DEFAULT_BASE = "https://dashscope.aliyuncs.com"
DEFAULT_MODEL = "wan2.2-t2i-flash"
NEGATIVE = "文字, 字母, 水印, logo, 人, 手, 餐具上的文字, 卡通, 插画, 3D渲染, 畸形食物, 低质量, 模糊, 过度饱和"


class PhotoError(Exception):
    pass


def prompt(key):
    look = RECIPES[key]["look"]
    return (f"{look}。真实的家常美食摄影，45度俯拍，一人份，盛在简洁的白色或浅色盘碗中，"
            "浅色木纹餐桌，柔和的自然窗光，浅景深，食物质感真实诱人，高清细节，画面干净，无文字无水印")


def _headers(key):
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def generate(api_key, text, base=DEFAULT_BASE, model=DEFAULT_MODEL, http=requests, sleep=time.sleep, timeout_s=120):
    """Create an async Wan task, poll it, return the PNG/JPEG bytes of the first image."""
    base = (base or DEFAULT_BASE).rstrip("/")
    r = http.post(f"{base}/api/v1/services/aigc/text2image/image-synthesis",
                  headers=dict(_headers(api_key), **{"X-DashScope-Async": "enable"}),
                  json={"model": model, "input": {"prompt": text, "negative_prompt": NEGATIVE},
                        "parameters": {"size": "1024*768", "n": 1, "prompt_extend": False, "watermark": False}},
                  timeout=30)
    body = r.json() if r.content else {}
    if r.status_code != 200 or "output" not in body:
        raise PhotoError(f"{r.status_code} {body.get('code', '')} {body.get('message', '')}".strip())
    task = body["output"]["task_id"]
    waited = 0
    while waited < timeout_s:
        sleep(3); waited += 3
        q = http.get(f"{base}/api/v1/tasks/{task}", headers=_headers(api_key), timeout=30).json()
        out = q.get("output", {})
        status = out.get("task_status")
        if status == "SUCCEEDED":
            url = next((x["url"] for x in out.get("results", []) if x.get("url")), None)
            if not url:
                raise PhotoError(next((x.get("message", "") for x in out.get("results", [])), "no image"))
            img = http.get(url, timeout=60)
            if img.status_code != 200:
                raise PhotoError(f"download {img.status_code}")
            return img.content
        if status in ("FAILED", "CANCELED", "UNKNOWN"):
            raise PhotoError(f"{status} {out.get('code', '')} {out.get('message', '')}".strip())
    raise PhotoError("timeout")


def compress(raw, size=(720, 540)):
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = im.size
    tw, th = size
    scale = max(tw / w, th / h)
    im = im.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
    left, top = (im.width - tw) // 2, (im.height - th) // 2
    im = im.crop((left, top, left + tw, top + th))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=80, optimize=True, progressive=True)
    return out.getvalue()


def save(db, key, jpg, model):
    db.collection(COLLECTION).document(key).set({
        "jpg": base64.b64encode(jpg).decode(), "v": hashlib.sha256(jpg).hexdigest()[:10],
        "model": model, "at": dt.datetime.now(dt.timezone.utc).isoformat()})
    _CACHE["urls"] = None


def delete(db, key):
    db.collection(COLLECTION).document(key).delete()
    (STATIC / f"{key}.jpg").unlink(missing_ok=True)
    _CACHE["urls"] = None


_CACHE = {"t": 0.0, "urls": None}


def sync(db, ttl=600):
    """Make sure every stored photo exists under static/dishes; return {key: url} (cached per process).
    Only the first visitor after a restart waits; later refreshes run in the background."""
    if _CACHE["urls"] is None:
        with boot.PHOTOS:
            return dict(_CACHE["urls"]) if _CACHE["urls"] is not None else _load(db)
    if time.time() - _CACHE["t"] >= ttl:
        _CACHE["t"] = time.time()
        threading.Thread(target=_refresh, args=(db,), daemon=True).start()
    return dict(_CACHE["urls"])


def _refresh(db):
    try:
        with boot.PHOTOS:
            _load(db)
    except Exception as e:
        print("photo refresh failed", type(e).__name__, file=sys.stderr)


def _load(db):
    urls = {}
    try:
        STATIC.mkdir(parents=True, exist_ok=True)
        writable = True
    except OSError:
        writable = False
    for doc in db.collection(COLLECTION).stream():
        d = doc.to_dict() or {}
        if not d.get("jpg"):
            continue
        v = d.get("v", "")
        path = STATIC / f"{doc.id}.jpg"
        marker = STATIC / f"{doc.id}.v"
        if writable:
            try:
                if not path.exists() or not marker.exists() or marker.read_text() != v:
                    path.write_bytes(base64.b64decode(d["jpg"]))
                    marker.write_text(v)
                urls[doc.id] = f"app/static/dishes/{doc.id}.jpg?v={v}"
                continue
            except OSError:
                pass
        urls[doc.id] = "data:image/jpeg;base64," + d["jpg"]
    _CACHE.update(t=time.time(), urls=urls)
    return dict(urls)


def settings(secrets):
    return dict(key=secrets.get("DASHSCOPE_API_KEY", ""),
                base=secrets.get("DASHSCOPE_BASE_URL", DEFAULT_BASE),
                model=secrets.get("DASHSCOPE_IMAGE_MODEL", DEFAULT_MODEL))


def make(db, key, cfg, **kw):
    jpg = compress(generate(cfg["key"], prompt(key), cfg["base"], cfg["model"], **kw))
    save(db, key, jpg, cfg["model"])
    return jpg
