"""Character-level Transformer transliterator, Roman <-> Devanagari (Hindi).

Data: Google Research Dakshina v1.0 (Roark et al., LREC 2020) - native-script Hindi words with
romanisations attested by native speakers (lexicon train/dev/test) plus the token-aligned
romanised Wikipedia sentences. One model serves both directions via a target-direction tag.

Metrics follow the Dakshina paper: top-1 word accuracy and character error rate on the
official test lexicon (we report both directions).
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import torch
import torch.nn as nn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bhasha.config import MODELS_DIR, RAW_DIR  # noqa: E402

DAK = RAW_DIR / "dakshina" / "dakshina_dataset_v1.0" / "hi"
PAD, BOS, EOS, UNK, TO_DEV, TO_LAT = 0, 1, 2, 3, 4, 5
SPECIALS = ["<pad>", "<s>", "</s>", "<unk>", "<2dev>", "<2lat>"]
MAXLEN = 32


def read_lex(split):
    rows = []
    for line in (DAK / "lexicons" / f"hi.translit.sampled.{split}.tsv").read_text(encoding="utf-8").splitlines():
        p = line.split("\t")
        if len(p) >= 2 and p[0] and p[1]:
            rows.append((p[0], p[1].lower(), int(p[2]) if len(p) > 2 and p[2].isdigit() else 1))
    return rows


def read_aligned(exclude):
    pairs = Counter()
    f = DAK / "romanized" / "hi.romanized.rejoined.aligned.cased_nopunct.tsv"
    for line in f.read_text(encoding="utf-8").splitlines():
        p = line.split("\t")
        if len(p) != 2:
            continue
        nat, rom = p[0].strip(), p[1].strip().lower()
        if not nat or not rom or nat in exclude or " " in nat or len(nat) > MAXLEN or len(rom) > MAXLEN:
            continue
        if not all("ऀ" <= c <= "ॿ" for c in nat) or not rom.isalpha():
            continue
        pairs[(nat, rom)] += 1
    return pairs


class Vocab:
    def __init__(self, chars):
        self.itos = SPECIALS + sorted(chars)
        self.stoi = {c: i for i, c in enumerate(self.itos)}

    def enc(self, s):
        return [self.stoi.get(c, UNK) for c in s]

    def dec(self, ids):
        return "".join(self.itos[i] for i in ids if i > 5)


class PosEnc(nn.Module):
    def __init__(self, d, maxlen=64):
        super().__init__()
        pe = torch.zeros(maxlen, d)
        pos = torch.arange(maxlen).unsqueeze(1)
        div = torch.exp(torch.arange(0, d, 2) * (-math.log(10000.0) / d))
        pe[:, 0::2] = torch.sin(pos * div)
        pe[:, 1::2] = torch.cos(pos * div)
        self.register_buffer("pe", pe.unsqueeze(0))

    def forward(self, x):
        return x + self.pe[:, : x.size(1)]


class Translit(nn.Module):
    def __init__(self, vocab_size, d=256, heads=4, layers=3, ff=1024, drop=0.1):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, d, padding_idx=PAD)
        self.pos = PosEnc(d)
        self.tf = nn.Transformer(d, heads, layers, layers, ff, drop, batch_first=True, norm_first=True)
        self.out = nn.Linear(d, vocab_size)
        self.d = d

    def encode(self, src):
        return self.tf.encoder(self.pos(self.emb(src) * math.sqrt(self.d)), src_key_padding_mask=src == PAD)

    def decode(self, mem, src, tgt):
        T = tgt.size(1)
        causal = torch.triu(torch.full((T, T), float("-inf"), device=tgt.device), 1)
        h = self.tf.decoder(self.pos(self.emb(tgt) * math.sqrt(self.d)), mem, tgt_mask=causal,
                            tgt_key_padding_mask=tgt == PAD, memory_key_padding_mask=src == PAD)
        return self.out(h)

    def forward(self, src, tgt_in):
        return self.decode(self.encode(src), src, tgt_in)


def make_example(vocab, src, tgt, direction):
    s = [TO_DEV if direction == "dev" else TO_LAT] + vocab.enc(src) + [EOS]
    t = [BOS] + vocab.enc(tgt) + [EOS]
    return s, t


def pad(seqs):
    L = max(len(s) for s in seqs)
    return torch.tensor([s + [PAD] * (L - len(s)) for s in seqs])


@torch.no_grad()
def beam_search(model, vocab, words, direction, device, beam=4, maxlen=MAXLEN + 2):
    """Batched over words, beam per word (small beams, short sequences -> fast enough)."""
    model.eval()
    results = []
    for w in words:
        s, _ = make_example(vocab, w, "", direction)
        src = torch.tensor([s], device=device)
        mem = model.encode(src)
        beams = [([BOS], 0.0)]
        done = []
        for _ in range(maxlen):
            cand = []
            tgt = pad([b[0] for b in beams]).to(device)
            logp = model.decode(mem.expand(len(beams), -1, -1), src.expand(len(beams), -1), tgt)[:, -1].log_softmax(-1)
            for bi, (seq, sc) in enumerate(beams):
                top = logp[bi].topk(beam)
                for lp, ix in zip(top.values.tolist(), top.indices.tolist()):
                    cand.append((seq + [ix], sc + lp))
            cand.sort(key=lambda x: x[1] / len(x[0]) ** 0.6, reverse=True)
            beams = []
            for seq, sc in cand:
                (done if seq[-1] == EOS else beams).append((seq, sc))
                if len(beams) == beam:
                    break
            if len(done) >= beam or not beams:
                break
        done = done or beams
        done.sort(key=lambda x: x[1] / len(x[0]) ** 0.6, reverse=True)
        results.append([vocab.dec(seq) for seq, _ in done[:beam]])
    return results


def cer(a, b):
    import difflib

    if not b:
        return float(bool(a))
    sm = difflib.SequenceMatcher(None, a, b)
    edits = sum(max(i2 - i1, j2 - j1) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal")
    return edits / len(b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--bs", type=int, default=512)
    ap.add_argument("--lr", type=float, default=7e-4)
    ap.add_argument("--eval-only", action="store_true", help="load the saved checkpoint and only evaluate")
    args = ap.parse_args()
    torch.manual_seed(0); random.seed(0)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    train, dev, test = read_lex("train"), read_lex("dev"), read_lex("test")
    held = {r[0] for r in dev + test}
    aligned = read_aligned(held)
    # native -> list of (roman, count) ; most frequent romanisation is the target for <2lat>
    nat2rom = defaultdict(Counter)
    for n, r, c in train:
        nat2rom[n][r] += c
    for (n, r), c in aligned.items():
        nat2rom[n][r] += c
    chars = set()
    for n, rs in nat2rom.items():
        chars.update(n)
        for r in rs:
            chars.update(r)
    for n, r, _ in dev + test:
        chars.update(n); chars.update(r)
    vocab = Vocab(chars)

    examples = []
    for n, rs in nat2rom.items():
        best_rom = rs.most_common(1)[0][0]
        examples.append(make_example(vocab, best_rom, n, "dev"))       # roman -> native (canonical)
        examples.append(make_example(vocab, n, best_rom, "lat"))       # native -> roman (canonical)
        for r, c in rs.most_common(4)[1:]:                              # extra attested romanisations
            if c >= 2:
                examples.append(make_example(vocab, r, n, "dev"))
    print(f"native words={len(nat2rom)} examples={len(examples)} vocab={len(vocab.itos)}", flush=True)

    model = Translit(len(vocab.itos)).to(device)
    out = MODELS_DIR / "translit_hi"
    t0 = time.time()
    if args.eval_only:
        model.load_state_dict(torch.load(out / "model.pt", map_location=device))
        (out / "vocab.json").write_text(json.dumps(vocab.itos, ensure_ascii=False), encoding="utf-8")
        return evaluate(model, vocab, test, examples, nat2rom, args, device, out, t0)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    steps = args.epochs * math.ceil(len(examples) / args.bs)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=args.lr, total_steps=steps, pct_start=0.1)
    crit = nn.CrossEntropyLoss(ignore_index=PAD, label_smoothing=0.1)
    t0 = time.time()
    for ep in range(args.epochs):
        model.train()
        random.shuffle(examples)
        tot, n = 0.0, 0
        for i in range(0, len(examples), args.bs):
            batch = examples[i:i + args.bs]
            src = pad([b[0] for b in batch]).to(device)
            tgt = pad([b[1] for b in batch]).to(device)
            logits = model(src, tgt[:, :-1])
            loss = crit(logits.reshape(-1, logits.size(-1)), tgt[:, 1:].reshape(-1))
            opt.zero_grad(); loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sched.step()
            tot += loss.item() * len(batch); n += len(batch)
        if ep % 5 == 0 or ep == args.epochs - 1:
            print(f"epoch {ep} loss={tot / n:.4f} {time.time() - t0:.0f}s", flush=True)

    out.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), out / "model.pt")
    (out / "vocab.json").write_text(json.dumps(vocab.itos, ensure_ascii=False), encoding="utf-8")
    return evaluate(model, vocab, test, examples, nat2rom, args, device, out, t0)


def evaluate(model, vocab, test, examples, nat2rom, args, device, out, t0):
    from bhasha.text.translit import rule_romanize
    # ---- evaluation on the official Dakshina test lexicon
    test_by_native = defaultdict(set)
    for n, r, _ in test:
        test_by_native[n].add(r)
    natives = sorted(test_by_native)
    # roman -> native: each attested romanisation is a query; gold is the native word
    rom_queries = [(r, n) for n, rs in test_by_native.items() for r in rs]
    random.Random(0).shuffle(rom_queries)
    rom_queries = rom_queries[:2000]
    hyp = beam_search(model, vocab, [r for r, _ in rom_queries], "dev", device)
    acc1 = sum(h[0] == g for h, (_, g) in zip(hyp, rom_queries)) / len(rom_queries)
    acc4 = sum(g in h for h, (_, g) in zip(hyp, rom_queries)) / len(rom_queries)
    cer_dev = sum(cer(h[0], g) for h, (_, g) in zip(hyp, rom_queries)) / len(rom_queries)
    # native -> roman: correct if the output is ANY attested romanisation of that word
    nat_q = natives[:2000]
    hyp2 = beam_search(model, vocab, nat_q, "lat", device)
    acc1_l = sum(h[0] in test_by_native[n] for h, n in zip(hyp2, nat_q)) / len(nat_q)
    cer_lat = sum(min(cer(h[0], r) for r in test_by_native[n]) for h, n in zip(hyp2, nat_q)) / len(nat_q)
    # rule-based baseline (Devanagari -> Roman) on the same queries
    rb = [rule_romanize(n) for n in nat_q]
    acc1_rb = sum(h in test_by_native[n] for h, n in zip(rb, nat_q)) / len(nat_q)
    cer_rb = sum(min(cer(h, r) for r in test_by_native[n]) for h, n in zip(rb, nat_q)) / len(nat_q)
    metrics = {
        "data": "Dakshina v1.0 Hindi (lexicon train + aligned romanised sentences)",
        "rule_based_devanagari_to_roman": {"test_queries": len(nat_q), "top1_acc_any_attested": acc1_rb, "cer_best_ref": cer_rb},
        "train_native_words": len(nat2rom), "train_examples": len(examples), "epochs": args.epochs,
        "roman_to_devanagari": {"test_queries": len(rom_queries), "top1_acc": acc1, "top4_acc": acc4, "cer": cer_dev},
        "devanagari_to_roman": {"test_queries": len(nat_q), "top1_acc_any_attested": acc1_l, "cer_best_ref": cer_lat},
        "params": sum(p.numel() for p in model.parameters()), "train_minutes": (time.time() - t0) / 60,
        "examples": [{"in": r, "gold": g, "pred": h[0]} for h, (r, g) in list(zip(hyp, rom_queries))[:15]],
    }
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: metrics[k] for k in ("roman_to_devanagari", "devanagari_to_roman", "rule_based_devanagari_to_roman")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
