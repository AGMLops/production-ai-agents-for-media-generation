import base64
import io
import os
import random
import string
import time
from datetime import datetime
from pathlib import Path

import requests
from PIL import Image, ImageOps


def base64_decode(b64: str) -> Image.Image:
    if "," in b64 and b64.strip().startswith("data:"):
        b64 = b64.split(",", 1)[1]
    png = base64.b64decode(b64)
    return Image.open(io.BytesIO(png))


def save_image(image: Image.Image, filename: str) -> str:
    path = Path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
    return str(path)


def save_video(video: bytes, filename: str) -> str:
    path = Path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(video)
    return str(path)


def generate_random_filename(prefix: str = "qwen", ext: str = "png"):
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    rand = "".join(random.choices(string.ascii_lowercase + string.digits, k=3))
    return f"out/quickstart/{prefix}_{ts}_{rand}.{ext}"


def _parse_size(size: str) -> tuple[int, int]:
    w_str, h_str = size.lower().split("x", 1)
    return int(w_str), int(h_str)


def size_to_aspect_ratio(size: str) -> str:
    """Map target WxH pixel size to the closest standard OpenRouter aspect_ratio."""
    w, h = _parse_size(size)
    ratio = w / h
    candidates = {
        "1:1": 1.0,
        "16:9": 16 / 9,
        "9:16": 9 / 16,
        "4:3": 4 / 3,
        "3:4": 3 / 4,
        "3:2": 3 / 2,
        "2:3": 2 / 3,
    }
    return min(candidates, key=lambda k: abs(candidates[k] - ratio))


class ImageGenerator:
    def __init__(
        self, endpoint: str, model: str, token: str | None = None, size: str = "1024x1024"
    ):
        self.endpoint = endpoint
        self.model = model
        self.token = token
        self.size = size  # 2.3 asks for the video's shape, 832x480

    def generate_image(self, prompt: str) -> Image.Image:
        request_data = {
            "model": self.model,
            "prompt": prompt,
            "size": self.size,
            "seed": 7,
            "response_format": "b64_json",
            "num_inference_steps": 20,
        }

        response = requests.post(
            f"{self.endpoint}/v1/images/generations",
            headers={"Authorization": f"Bearer {self.token}"} if self.token else {},
            json=request_data,
        )
        response.raise_for_status()
        response_json = response.json()

        b64 = response_json["data"][0]["b64_json"]
        return base64_decode(b64)

    def generate_image_tool(self, prompt: str) -> str:
        """
        Generate an illustration and save it, return the path.
        """
        png = self.generate_image(prompt)
        filename = generate_random_filename()
        return save_image(png, filename)


# Reference per-image prices (USD) for OpenRouter models when usage.cost is omitted
OPENROUTER_IMAGE_ESTIMATE_USD = {
    "black-forest-labs/flux.2-klein-4b": 0.014,
    "bytedance-seed/seedream-5-0-flash": 0.018,
    "qwen/qwen-image-2.1-turbo": 0.0184,
    "google/gemini-3.1-flash-lite-image": 0.030,
    "google/gemini-2.5-flash-image": 0.039,
}


class OpenRouterImageGenerator:
    """Drop-in replacement for ImageGenerator backed by OpenRouter Image API.

    Supports both OpenRouter Dedicated Image API (`POST /api/v1/images`, e.g. Flux/Seedream/Qwen)
    and Chat Completions image models (`POST /api/v1/chat/completions` with `modalities: ["image", "text"]`,
    e.g. Gemini Flash Image). Fits output cleanly to exact `size` (e.g. 832x480 or 480x832).
    """

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        size: str = "832x480",
        seed: int | None = 7,
        base_url: str = "https://openrouter.ai/api/v1",
        timeout: int = 180,
    ):
        self.model = model or os.getenv("OPENROUTER_IMAGE_MODEL", "black-forest-labs/flux.2-klein-4b")
        self.api_key = (api_key or os.getenv("OPENROUTER_API_KEY", "")).strip()
        self.size = size
        self.seed = seed
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.last_cost_usd: float = 0.0
        self.last_latency_s: float = 0.0

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise RuntimeError("OPENROUTER_API_KEY is not set. Add it to hw2/.env.")
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _is_chat_image_model(self) -> bool:
        mid = self.model.lower()
        return ("gemini" in mid and "image" in mid) or ("gpt-5" in mid and "image" in mid)

    def _load_image_from_url_or_b64(self, item: dict) -> Image.Image:
        if item.get("b64_json"):
            return base64_decode(item["b64_json"])
        url = item.get("url") or (item.get("image_url") or {}).get("url")
        if not url:
            raise RuntimeError(f"Unexpected OpenRouter image response item: {list(item.keys())}")
        if url.startswith("data:"):
            return base64_decode(url)
        img_resp = requests.get(url, timeout=self.timeout)
        img_resp.raise_for_status()
        return Image.open(io.BytesIO(img_resp.content))

    def _extract_cost(self, payload: dict) -> float:
        usage = payload.get("usage") or {}
        for key in ("cost", "total_cost"):
            if isinstance(usage.get(key), (int, float)):
                return float(usage[key])
        if isinstance(payload.get("cost"), (int, float)):
            return float(payload["cost"])
        return OPENROUTER_IMAGE_ESTIMATE_USD.get(self.model, 0.02)

    def _generate_via_chat(self, prompt: str, aspect_ratio: str) -> tuple[Image.Image, float]:
        body = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "modalities": ["image", "text"],
            "image_config": {"aspect_ratio": aspect_ratio},
        }
        resp = requests.post(
            f"{self.base_url}/chat/completions",
            headers=self._headers(),
            json=body,
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        message = (data.get("choices") or [{}])[0].get("message") or {}
        images = message.get("images") or []
        if not images:
            raise RuntimeError(f"OpenRouter chat model {self.model} returned no images: {data}")
        img = self._load_image_from_url_or_b64(images[0])
        return img, self._extract_cost(data)

    def _generate_via_images_api(
        self, prompt: str, aspect_ratio: str, seed: int | None
    ) -> tuple[Image.Image, float]:
        body: dict = {
            "model": self.model,
            "prompt": prompt,
            "aspect_ratio": aspect_ratio,
        }
        if seed is not None and "gemini" not in self.model.lower():
            body["seed"] = seed
        if "flux" in self.model.lower() or "seedream" in self.model.lower():
            body["output_format"] = "png"

        resp = requests.post(
            f"{self.base_url}/images",
            headers=self._headers(),
            json=body,
            timeout=self.timeout,
        )
        if resp.status_code in {400, 404, 405, 422}:
            return self._generate_via_chat(prompt, aspect_ratio)
        resp.raise_for_status()
        data = resp.json()
        items = data.get("data") or []
        if not items:
            raise RuntimeError(f"OpenRouter /images returned empty data: {data}")
        img = self._load_image_from_url_or_b64(items[0])
        return img, self._extract_cost(data)

    def generate_image(self, prompt: str, seed: int | None = None) -> Image.Image:
        started = time.monotonic()
        aspect_ratio = size_to_aspect_ratio(self.size)
        use_seed = self.seed if seed is None else seed

        if self._is_chat_image_model():
            img, cost = self._generate_via_chat(prompt, aspect_ratio)
        else:
            img, cost = self._generate_via_images_api(prompt, aspect_ratio, use_seed)

        target_w, target_h = _parse_size(self.size)
        if img.size != (target_w, target_h):
            img = ImageOps.fit(img.convert("RGB"), (target_w, target_h), Image.Resampling.LANCZOS)

        self.last_latency_s = time.monotonic() - started
        self.last_cost_usd = cost
        return img

    def generate_image_tool(self, prompt: str) -> str:
        """Generate an illustration via OpenRouter, save it, and return the local path."""
        png = self.generate_image(prompt)
        filename = generate_random_filename(prefix="openrouter")
        return save_image(png, filename)


def video_size(image_path: str, area: int = 640 * 480) -> str:
    # Keep the image's aspect ratio at about the same pixel count as 640x480.
    # Wan needs width and height divisible by 16.
    width, height = Image.open(image_path).size
    scale = (area / (width * height)) ** 0.5
    w = round(width * scale / 16) * 16
    h = round(height * scale / 16) * 16
    return f"{w}x{h}"


class VideoGenerator:
    def __init__(self, endpoint: str, model: str, token: str | None = None):
        self.endpoint = endpoint
        self.model = model
        self.token = token

    def generate_video(self, prompt: str, image_path: str, duration: float, fps: int) -> bytes:
        # Wan needs num_frames = 4k + 1 (e.g. 49, 81)
        num_frames = round(duration * fps / 4) * 4 + 1
        request_data = {
            "model": self.model,
            "prompt": prompt,
            "size": video_size(image_path),
            "num_frames": str(num_frames),
            "fps": str(fps),
            "num_inference_steps": "20",
            "guidance_scale": "1.0",
            "guidance_scale_2": "1.0",
            "flow_shift": "12.0",
            "boundary_ratio": "0.875",
            "seed": "7",
        }

        image_bytes = Path(image_path).read_bytes()

        response = requests.post(
            f"{self.endpoint}/v1/videos/sync",
            headers={"Authorization": f"Bearer {self.token}"} if self.token else {},
            data=request_data,
            files={"input_reference": ("frame.png", image_bytes, "image/png")},
            timeout=1800,
        )
        response.raise_for_status()

        return response.content

    def generate_video_tool(
        self, prompt: str, image_path: str, duration: float = 5.0, fps: int = 16
    ) -> str:
        """
        Animate an image into a short clip and save it, return the path.
        The image becomes the first frame of the video.
        duration is the clip length in seconds (keep it at 5 or less),
        fps is frames per second (16 by default).
        """
        mp4 = self.generate_video(prompt, image_path, duration, fps)
        filename = generate_random_filename(prefix="wan", ext="mp4")
        return save_video(mp4, filename)
