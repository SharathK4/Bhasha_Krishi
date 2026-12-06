"""Crop-doctor: leaf image -> disease diagnosis card.

Pipeline
  1. image quality checks   resolution, blur (variance of Laplacian), exposure
  2. open-set gate (CLIP)   is it a plant leaf at all? which crop? (zero-shot over 40+ crops)
  3. classifier             ConvNeXt-Tiny fine-tuned on PlantVillage (38) + Indian rice leaf diseases (4)
                            with flip test-time augmentation
  4. explanation            Grad-CAM heat-map (RGBA PNG, alpha = attention) over the leaf
  5. knowledge              PlantVillage library entry + what KCC experts advised for that disease
"""
from __future__ import annotations

import base64
import io
import json
import threading
import time

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from ..config import CLIP_MODEL, KB_DIR, MODELS_DIR, device

MEAN, STD = np.array([0.485, 0.456, 0.406]), np.array([0.229, 0.224, 0.225])
SUPPORTED_CROPS = ["apple", "blueberry", "cherry", "maize", "grape", "citrus", "peach", "capsicum", "potato", "raspberry",
                   "soybean", "squash", "strawberry", "tomato", "rice"]
# zero-shot crop vocabulary: supported crops + common Indian crops the classifier was NOT trained on
CLIP_CROPS = SUPPORTED_CROPS + ["wheat", "cotton", "chilli", "okra", "brinjal", "banana", "mango", "sugarcane", "mustard",
                                "groundnut", "chickpea", "pigeon pea", "onion", "cabbage", "cauliflower", "cucumber",
                                "papaya", "guava", "pomegranate", "tea", "coffee", "coconut", "turmeric", "bitter gourd",
                                "bottle gourd", "pumpkin", "watermelon", "marigold", "rose", "money plant"]
CROP_OF_CLASS = {"Apple": "apple", "Blueberry": "blueberry", "Cherry": "cherry", "Maize": "maize", "Grape": "grape",
                 "Citrus": "citrus", "Peach": "peach", "Capsicum": "capsicum", "Potato": "potato", "Raspberry": "raspberry",
                 "Soybean": "soybean", "Squash / pumpkin": "squash", "Strawberry": "strawberry", "Tomato": "tomato",
                 "Rice (paddy)": "rice"}
NON_PLANT = ["a photo of a person", "a photo of a face", "a screenshot of text", "a document or paper", "an animal",
             "a vehicle", "a building", "food on a plate", "a cartoon or drawing", "a hand", "the sky", "a phone or laptop"]
def _vec(o):
    """CLIP feature calls return a tensor (transformers 4) or an output object whose pooler_output is the projection (5)."""
    return o if hasattr(o, "norm") else o.pooler_output


PLANT = ["a close-up photo of a plant leaf", "a photo of a diseased crop leaf", "a photo of leaves of a crop plant",
         "a photo of a plant in a field"]


class Diagnoser:
    def __init__(self):
        import timm
        import torch

        d = MODELS_DIR / "disease"
        self.classes = json.loads((d / "classes.json").read_text())
        self.info = json.loads((KB_DIR / "disease_classes.json").read_text(encoding="utf-8"))
        self.library = json.loads((KB_DIR / "plantvillage_library.json").read_text(encoding="utf-8"))
        self.metrics = json.loads((d / "metrics.json").read_text())
        self.dev = device()
        self.model = timm.create_model("convnext_tiny.fb_in22k_ft_in1k", pretrained=False, num_classes=len(self.classes))
        sd = torch.load(d / "model.pt", map_location="cpu")
        self.model.load_state_dict({k: v.float() for k, v in sd.items()})
        self.model.to(self.dev).eval()
        self.lock = threading.Lock()
        self.clip = None
        self._acts = self._grads = None
        self.model.stages[-1].register_forward_hook(self._fwd_hook)

    def _fwd_hook(self, m, i, o):
        self._acts = o
        if o.requires_grad:
            o.register_hook(lambda g: setattr(self, "_grads", g))

    # ------------------------------------------------------------------ helpers
    def _load_clip(self):
        if self.clip is None:
            import torch
            from transformers import CLIPModel, CLIPProcessor

            m = CLIPModel.from_pretrained(CLIP_MODEL).to(self.dev).eval()
            p = CLIPProcessor.from_pretrained(CLIP_MODEL)
            with torch.no_grad():
                def emb(texts):
                    t = p(text=texts, return_tensors="pt", padding=True).to(self.dev)
                    e = _vec(m.get_text_features(**t))
                    return e / e.norm(dim=-1, keepdim=True)
                self.clip = {"m": m, "p": p, "gate": emb(PLANT + NON_PLANT),
                             "crops": emb([f"a photo of a {c} plant leaf" for c in CLIP_CROPS])}
        return self.clip

    @staticmethod
    def quality(img: Image.Image) -> dict:
        g = np.asarray(img.convert("L").resize((256, 256)), dtype=np.float32)
        lap = (g[1:-1, 2:] + g[1:-1, :-2] + g[2:, 1:-1] + g[:-2, 1:-1] - 4 * g[1:-1, 1:-1])
        blur = float(lap.var())
        bright = float(g.mean())
        issues = []
        if min(img.size) < 120:
            issues.append("low resolution - move closer to the leaf")
        if blur < 40:
            issues.append("image looks blurry - hold the phone steady and tap to focus")
        if bright < 45:
            issues.append("too dark - take the photo in daylight")
        elif bright > 225:
            issues.append("over-exposed - avoid direct glare on the leaf")
        return {"sharpness": round(blur, 1), "brightness": round(bright, 1), "issues": issues, "ok": not issues}

    def _tensor(self, img: Image.Image):
        import torch

        im = ImageOps.fit(img.convert("RGB"), (224, 224), Image.BICUBIC, centering=(0.5, 0.5))
        x = (np.asarray(im, dtype=np.float32) / 255.0 - MEAN) / STD
        return torch.from_numpy(x.transpose(2, 0, 1)).float().unsqueeze(0).to(self.dev), im

    def _clip_check(self, img: Image.Image) -> dict:
        import torch

        c = self._load_clip()
        with torch.no_grad():
            px = c["p"](images=img.convert("RGB"), return_tensors="pt").to(self.dev)
            iv = _vec(c["m"].get_image_features(**px))
            iv = iv / iv.norm(dim=-1, keepdim=True)
            gate = (100 * iv @ c["gate"].T).softmax(-1)[0].cpu().numpy()
            crops = (100 * iv @ c["crops"].T).softmax(-1)[0].cpu().numpy()
        plant_p = float(gate[: len(PLANT)].sum())
        top = np.argsort(-crops)[:3]
        return {"plant_prob": round(plant_p, 3),
                "non_plant_guess": NON_PLANT[int(np.argmax(gate[len(PLANT):]))].replace("a photo of ", ""),
                "crop_guess": [{"crop": CLIP_CROPS[i], "p": round(float(crops[i]), 3)} for i in top]}

    def _gradcam(self, x, cls_idx: int) -> str:
        import torch

        self.model.zero_grad(set_to_none=True)
        x = x.clone().requires_grad_(True)
        logits = self.model(x)
        logits[0, cls_idx].backward()
        acts, grads = self._acts.detach()[0], self._grads.detach()[0]
        w = grads.mean(dim=(1, 2), keepdim=True)
        cam = torch.relu((w * acts).sum(0)).cpu().numpy()
        cam = cam / (cam.max() + 1e-6)
        heat = Image.fromarray((cam * 255).astype(np.uint8)).resize((224, 224), Image.BICUBIC).filter(ImageFilter.GaussianBlur(4))
        a = np.asarray(heat, dtype=np.float32) / 255.0
        rgba = np.zeros((224, 224, 4), dtype=np.uint8)
        # warm amber -> terracotta ramp, alpha follows attention (transparent where the model did not look)
        rgba[..., 0] = (214 + 30 * a).clip(0, 255)
        rgba[..., 1] = (160 - 90 * a).clip(0, 255)
        rgba[..., 2] = (60 - 30 * a).clip(0, 255)
        rgba[..., 3] = (np.clip((a - 0.15) / 0.85, 0, 1) ** 1.2 * 210).astype(np.uint8)
        buf = io.BytesIO()
        Image.fromarray(rgba, "RGBA").save(buf, "PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

    # ------------------------------------------------------------------ main
    def diagnose(self, image_bytes: bytes, use_clip: bool = True) -> dict:
        import torch

        t0 = time.time()
        img = Image.open(io.BytesIO(image_bytes))
        img = ImageOps.exif_transpose(img).convert("RGB")
        q = self.quality(img)
        res = {"quality": q, "timings": {}}
        with self.lock:
            if use_clip:
                t1 = time.time()
                res["gate"] = self._clip_check(img)
                res["timings"]["clip_ms"] = round((time.time() - t1) * 1000)
                if res["gate"]["plant_prob"] < 0.35:
                    res.update({"status": "not_a_plant", "message": f"This does not look like a crop leaf (it looks like "
                                f"{res['gate']['non_plant_guess']}). Please upload a close, well-lit photo of one affected leaf."})
                    return res
            x, im224 = self._tensor(img)
            t2 = time.time()
            with torch.no_grad():
                p = (self.model(x).softmax(-1) + self.model(torch.flip(x, dims=[3])).softmax(-1)) / 2
            p = p[0].float().cpu().numpy()
            res["timings"]["classifier_ms"] = round((time.time() - t2) * 1000)
            top = np.argsort(-p)[:5]
            t3 = time.time()
            heat = self._gradcam(x, int(top[0]))
            res["timings"]["gradcam_ms"] = round((time.time() - t3) * 1000)
        buf = io.BytesIO()
        im224.save(buf, "JPEG", quality=88)
        res["image"] = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
        res["heatmap"] = heat
        res["top"] = [{"class": self.classes[i], "p": round(float(p[i]), 4), **{k: self.info[self.classes[i]][k] for k in
                       ("crop", "crop_hi", "disease", "disease_hi", "kind", "kind_label", "healthy")}} for i in top]
        best = self.info[self.classes[int(top[0])]]
        conf = float(p[top[0]])
        res["prediction"] = {**best, "confidence": round(conf, 4)}
        lib = self.library[best["pv_index"]] if best.get("pv_index") is not None else None
        if lib:
            res["library"] = {k: lib[k] for k in ("name", "pathogen", "category", "symptoms", "cause", "comments", "management",
                                                  "image", "image_credit", "image_license", "source_url")}
        # open-set reasoning: crop disagreement between CLIP and the classifier
        status = "ok"
        if use_clip and "gate" in res:
            g = res["gate"]["crop_guess"][0]
            pred_crop = CROP_OF_CLASS.get(best["crop"], "")
            if g["crop"] not in SUPPORTED_CROPS and g["p"] >= 0.5 and conf < 0.97:
                status = "unsupported_crop"
                res["message"] = (f"This looks like a {g['crop']} leaf. The image model is trained on {len(SUPPORTED_CROPS)} crops "
                                  f"({', '.join(SUPPORTED_CROPS)}), so treat the result below as unreliable - describe the "
                                  f"symptoms in the chat for advice from KCC records.")
            elif pred_crop and g["crop"] != pred_crop and g["p"] >= 0.6 and conf < 0.8:
                status = "crop_mismatch"
                res["message"] = f"The leaf looks like {g['crop']} but the disease model sees {best['crop']}; please confirm the crop."
        if status == "ok" and conf < 0.55:
            status = "uncertain"
            res["message"] = "Low confidence - the top possibilities are shown. A sharper photo of a single affected leaf will help."
        if status == "ok" and q["issues"] and conf < 0.8:
            status = "uncertain"
            res["message"] = "Photo quality may be affecting the result: " + "; ".join(q["issues"])
        res["status"] = status
        res["model"] = {"arch": self.metrics["arch"], "test_accuracy": self.metrics["test_accuracy"],
                        "test_macro_f1": self.metrics["test_macro_f1"], "classes": len(self.classes),
                        "train_images": self.metrics["train_images"], "test_images": self.metrics["test_images"]}
        res["timings"]["total_ms"] = round((time.time() - t0) * 1000)
        return res


_D: Diagnoser | None = None
_DL = threading.Lock()


def get() -> Diagnoser:
    global _D
    with _DL:
        if _D is None:
            _D = Diagnoser()
    return _D
