"""CLIP text-image similarity for scoring renders against their prompts."""
import torch
from PIL import Image
from transformers import CLIPModel, CLIPProcessor

MODEL = "openai/clip-vit-base-patch16"


class ClipScorer:
    def __init__(self, name=MODEL):
        self.model = CLIPModel.from_pretrained(name).eval()
        self.proc = CLIPProcessor.from_pretrained(name)

    @torch.no_grad()
    def score(self, prompts, image_paths, batch=16):
        """CLIPScore-style: 100 * cosine(text, image); None image -> 0."""
        out = []
        for i in range(0, len(prompts), batch):
            ps, ims = prompts[i:i + batch], image_paths[i:i + batch]
            ok = [j for j, p in enumerate(ims) if p]
            res = [0.0] * len(ps)
            if ok:
                imgs = [Image.open(ims[j]).convert("RGB") for j in ok]
                enc = self.proc(text=[ps[j] for j in ok], images=imgs, return_tensors="pt", padding=True,
                                truncation=True, max_length=77)
                t = self.model.get_text_features(input_ids=enc["input_ids"], attention_mask=enc["attention_mask"])
                v = self.model.get_image_features(pixel_values=enc["pixel_values"])
                t = t if torch.is_tensor(t) else t.pooler_output
                v = v if torch.is_tensor(v) else v.pooler_output
                t = t / t.norm(dim=-1, keepdim=True)
                v = v / v.norm(dim=-1, keepdim=True)
                for k, j in enumerate(ok):
                    res[j] = 100.0 * float((t[k] * v[k]).sum())
            out += res
        return out
