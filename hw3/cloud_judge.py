"""Run inside the course Docker image on Nebius, after all generation jobs."""
import csv
import hashlib
import json
import sys
from pathlib import Path

import torch
from PIL import Image
from transformers import AutoProcessor, Qwen3VLForConditionalGeneration

MODEL = "Qwen/Qwen3-VL-4B-Instruct"
REV = "ebb281ec70b05090aa6165b016eac8ec08e71b17"


@torch.inference_mode()
def main(root):
    with open("/inputs/kids.csv", newline="") as stream:
        orders = list(csv.DictReader(stream))
    target = root / "verdicts"
    target.mkdir(exist_ok=True)
    processor = AutoProcessor.from_pretrained(MODEL, revision=REV)
    processor.tokenizer.padding_side = "left"
    model = Qwen3VLForConditionalGeneration.from_pretrained(
        MODEL, revision=REV, dtype=torch.bfloat16, device_map="cuda:0").eval()
    for i in range(0, len(orders), 8):
        todo, chats = [], []
        for row in orders[i:i+8]:
            key = row["id"]
            path = root / row["attempt"] / "cards" / key / "illustration.png"
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != row["digest"]:
                raise ValueError(key)
            dest = target / f"{key}.json"
            if dest.exists() and json.loads(dest.read_text()).get("sha256") == digest:
                continue
            brief = ("Judge this winter watercolor. All gifts in the following list must be "
                     "clearly recognizable in the foreground: " + row["wishlist"] +
                     ". Reject if any listed item is missing, or if any person, readable lettering "
                     "or logo appears. Ignore other decorations. Start with PASS or RETRY, "
                     "then a short specific reason in English. At most 25 words.")
            chats.append([{"role":"user","content":[
                {"type":"image","image":Image.open(path).convert("RGB")},
                {"type":"text","text":brief}]}])
            todo.append((key,dest,digest))
        if not todo:
            continue
        inputs = processor.apply_chat_template(chats, tokenize=True, padding=True,
            add_generation_prompt=True, return_dict=True, return_tensors="pt").to(model.device)
        outputs = model.generate(**inputs, max_new_tokens=64, do_sample=False)
        replies = processor.batch_decode(outputs[:,inputs.input_ids.shape[1]:], skip_special_tokens=True)
        for (key,dest,digest), reply in zip(todo,replies,strict=True):
            answer = reply.strip().strip("*").upper()
            verdict = next((v for v in ("PASS","RETRY") if answer.startswith(v)), "UNPARSEABLE")
            dest.write_text(json.dumps(dict(id=key,sha256=digest,verdict=verdict,
                                            response=reply,model=MODEL,revision=REV)))
        print("Reviewed through",i+len(todo),flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
