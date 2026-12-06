import os, sys, time
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
from huggingface_hub import hf_hub_download
RAW = os.path.join(os.environ.get("BK_ARTIFACTS", "C:/tmp/bhasha_krishi"), "raw")
jobs = [
    ("Omegaindebt/Kisan_Call_Centre_Transcripts", "data/train-00000-of-00001.parquet", "kcc"),
    ("skylord/kcc-sample-110k", "data/train-00000-of-00001.parquet", "kcc110k"),
    ("Anvesh-Lankala/Copy_Dakshina_Google_research_dataset", None, "dakshina_hf"),
    ("Project-AgML/rice_leaf_disease_classification_india", "data/train-00000-of-00001.parquet", "rice_india"),
    ("mohanty/PlantVillage", "splits/color_train.txt", "plantvillage"),
    ("mohanty/PlantVillage", "splits/color_test.txt", "plantvillage"),
    ("mohanty/PlantVillage", "data.zip", "plantvillage"),
]
for repo, fn, sub in jobs:
    t = time.time()
    dest = os.path.join(RAW, sub)
    os.makedirs(dest, exist_ok=True)
    try:
        if fn is None:
            from huggingface_hub import snapshot_download
            p = snapshot_download(repo, repo_type="dataset", local_dir=dest)
        else:
            p = hf_hub_download(repo, fn, repo_type="dataset", local_dir=dest)
        print(f"OK {repo}/{fn} -> {p} in {time.time()-t:.0f}s", flush=True)
    except Exception as e:
        print(f"FAIL {repo}/{fn}: {e}", flush=True)
print("ALL_DONE", flush=True)
