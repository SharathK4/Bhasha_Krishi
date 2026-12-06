import time
from huggingface_hub import snapshot_download
for rid, pats in [("Qwen/Qwen3-4B-Instruct-2507", None),
                  ("cross-encoder/mmarco-mMiniLMv2-L12-H384-v1", None),
                  ("openai/clip-vit-base-patch32", ["*.json", "*.txt", "*.safetensors"]),
                  ("facebook/nllb-200-distilled-600M", ["*.json", "*.model", "*.bin", "*.safetensors", "*.txt"])]:
    t = time.time()
    try:
        p = snapshot_download(rid, allow_patterns=pats)
        print("OK", rid, p, f"{time.time() - t:.0f}s", flush=True)
    except Exception as e:
        print("ERR", rid, e, flush=True)
print("ALL_DONE")
