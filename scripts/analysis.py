# -*- coding: utf-8 -*-
"""
============================================================
LANGKAH 3 — ANALISIS & VISUALISASI
============================================================
Menganalisis frekuensi kata "bisa" dan "dapat" pada
100 artikel akademis (50 linguistik + 50 pendidikan).

Input:
  data/corpus_linguistik/*.txt (50 file dari Langkah 1)
  data/corpus_pendidikan/*.txt  (50 file dari Langkah 1)

Output:
  hasil/statistik/analysis_results.json
  hasil/visualisasi/01_total_frequency.png
  hasil/visualisasi/02_mean_moe_raw.png
  hasil/visualisasi/03_mean_moe_normalised.png
  hasil/visualisasi/04_boxplot.png
  hasil/visualisasi/05_scatter_bisa_vs_dapat.png
  hasil/visualisasi/06_forest_plot_ci.png

Statistik yang dihasilkan:
  • Frekuensi mentah (raw count)
  • Frekuensi normalised (per 1.000 kata)
  • Mean, SD, SE, Margin of Error (95% CI)
  • Distribusi per teks (boxplot, scatter)
  • Forest plot confidence interval

Dependencies:
  pip install matplotlib numpy
============================================================
"""

import sys
import io

# Set UTF-8 output untuk Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")

import os
import re
import json
import math

# Non-interactive matplotlib backend untuk server/CI
import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

# ── paths ──────────────────────────────────────────────────
BASE   = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
LING   = os.path.join(BASE, "data", "corpus_linguistik")
EDU    = os.path.join(BASE, "data", "corpus_pendidikan")
OUT    = os.path.join(BASE, "hasil", "visualisasi")
STATS  = os.path.join(BASE, "hasil", "statistik")

os.makedirs(OUT, exist_ok=True)
os.makedirs(STATS, exist_ok=True)

Z = 1.96   # 95 % confidence

# ── palette ────────────────────────────────────────────────
C_LING      = "#6366f1"   # indigo‑500
C_EDU       = "#f59e0b"   # amber‑500
C_BISA      = "#10b981"   # emerald‑500
C_DAPAT     = "#ef4444"   # red‑500
C_BG        = "#0f172a"   # slate‑900
C_CARD      = "#1e293b"   # slate‑800
C_TEXT      = "#e2e8f0"   # slate‑200
C_GRID      = "#334155"   # slate‑700
C_ACCENT    = "#38bdf8"   # sky‑400


# ═══════════════════════════════════════════════════════════
#  UTILITIES
# ═══════════════════════════════════════════════════════════

def count_word(text: str, word: str) -> int:
    return len(re.findall(rf"\b{re.escape(word.lower())}\b", text.lower()))


def load_corpus(directory: str, prefix: str, n: int = 50):
    """Load *n* texts, return list of dicts."""
    texts = []
    for i in range(1, n + 1):
        fp = os.path.join(directory, f"{prefix}_{i:03d}.txt")
        if not os.path.exists(fp):
            continue
        with open(fp, "r", encoding="utf-8") as f:
            raw = f.read()
        # strip header (everything before the '====…' separator)
        parts = raw.split("=" * 60, 1)
        body = parts[1] if len(parts) > 1 else raw
        word_count = len(body.split())
        texts.append(dict(
            file=f"{prefix}_{i:03d}.txt",
            text=body,
            word_count=word_count,
            bisa=count_word(body, "bisa"),
            dapat=count_word(body, "dapat"),
        ))
    return texts


def stats(values):
    """Return dict of descriptive + inferential statistics."""
    n    = len(values)
    mean = sum(values) / n
    var  = sum((x - mean) ** 2 for x in values) / (n - 1)
    sd   = math.sqrt(var)
    se   = sd / math.sqrt(n)
    moe  = Z * se
    return dict(values=values, n=n, mean=mean, sd=sd, se=se,
                moe=moe, ci_lo=mean - moe, ci_hi=mean + moe,
                ci_width=2 * moe)


# ── matplotlib global style ───────────────────────────────
plt.rcParams.update({
    "figure.facecolor":   C_BG,
    "axes.facecolor":     C_CARD,
    "axes.edgecolor":     C_GRID,
    "axes.labelcolor":    C_TEXT,
    "axes.titleweight":   "bold",
    "text.color":         C_TEXT,
    "xtick.color":        C_TEXT,
    "ytick.color":        C_TEXT,
    "grid.color":         C_GRID,
    "grid.alpha":         0.4,
    "font.family":        "sans-serif",
    "font.size":          11,
    "legend.facecolor":   C_CARD,
    "legend.edgecolor":   C_GRID,
    "legend.fontsize":    10,
    "savefig.dpi":        180,
    "savefig.bbox":       "tight",
    "savefig.facecolor":  C_BG,
})


# ═══════════════════════════════════════════════════════════
#  LOAD DATA
# ═══════════════════════════════════════════════════════════

print("=" * 65)
print("  ANALISIS KORPUS — 100 ARTIKEL (50 Linguistik + 50 Pendidikan)")
print("=" * 65)

ling = load_corpus(LING, "ling", 50)
edu  = load_corpus(EDU,  "edu",  50)

print(f"\n  Loaded  {len(ling)} linguistik texts,  {len(edu)} pendidikan texts")

# Validate we have corpus files
if len(ling) == 0 or len(edu) == 0:
    print(f"\n❌ ERROR: Corpus files not found!")
    print(f"   Linguistik files: {LING}")
    print(f"   Pendidikan files: {EDU}")
    print(f"   Please run scrape_articles.py first")
    sys.exit(1)

# ── frequency tables ──────────────────────────────────────
ling_bisa  = [t["bisa"]  for t in ling]
ling_dapat = [t["dapat"] for t in ling]
edu_bisa   = [t["bisa"]  for t in edu]
edu_dapat  = [t["dapat"] for t in edu]

ling_words = [t["word_count"] for t in ling]
edu_words  = [t["word_count"] for t in edu]

# normalised per 1 000 words
ling_bisa_n  = [t["bisa"]  / t["word_count"] * 1000 for t in ling]
ling_dapat_n = [t["dapat"] / t["word_count"] * 1000 for t in ling]
edu_bisa_n   = [t["bisa"]  / t["word_count"] * 1000 for t in edu]
edu_dapat_n  = [t["dapat"] / t["word_count"] * 1000 for t in edu]


# ═══════════════════════════════════════════════════════════
#  STATISTICS
# ═══════════════════════════════════════════════════════════

def section(title):
    print(f"\n{'─' * 65}\n  {title}\n{'─' * 65}")


section("FREKUENSI MENTAH (RAW COUNT)")

def print_table(label, texts):
    print(f"\n  {label}")
    print(f"  {'No':<4} {'File':<16} {'Words':>6}  {'bisa':>5}  {'dapat':>6}")
    print(f"  {'─'*4} {'─'*16} {'─'*6}  {'─'*5}  {'─'*6}")
    for i, t in enumerate(texts, 1):
        print(f"  {i:<4} {t['file']:<16} {t['word_count']:>6}  {t['bisa']:>5}  {t['dapat']:>6}")
    total_b = sum(t["bisa"] for t in texts)
    total_d = sum(t["dapat"] for t in texts)
    total_w = sum(t["word_count"] for t in texts)
    print(f"  {'─'*4} {'─'*16} {'─'*6}  {'─'*5}  {'─'*6}")
    print(f"  {'':4} {'TOTAL':<16} {total_w:>6}  {total_b:>5}  {total_d:>6}")

print_table("Korpus LINGUISTIK (50 teks)", ling)
print_table("Korpus PENDIDIKAN (50 teks)", edu)


# ── descriptive stats ─────────────────────────────────────
section("STATISTIK DESKRIPTIF & INFERENSIAL (n = 50)")

s_lb = stats(ling_bisa);    s_ld = stats(ling_dapat)
s_eb = stats(edu_bisa);     s_ed = stats(edu_dapat)

# normalised
s_lb_n = stats(ling_bisa_n);  s_ld_n = stats(ling_dapat_n)
s_eb_n = stats(edu_bisa_n);   s_ed_n = stats(edu_dapat_n)

def show(label, s):
    print(f"\n  {label}")
    print(f"    Mean  = {s['mean']:.2f}")
    print(f"    SD    = {s['sd']:.2f}")
    print(f"    SE    = {s['se']:.2f}")
    print(f"    MoE   = {s['moe']:.2f}")
    print(f"    95%CI = [{s['ci_lo']:.2f} , {s['ci_hi']:.2f}]  (width {s['ci_width']:.2f})")

print("\n  ── Raw Count ──")
show("Linguistik  'bisa'",  s_lb)
show("Linguistik  'dapat'", s_ld)
show("Pendidikan  'bisa'",  s_eb)
show("Pendidikan  'dapat'", s_ed)

print("\n  ── Normalised (per 1 000 words) ──")
show("Linguistik  'bisa'",  s_lb_n)
show("Linguistik  'dapat'", s_ld_n)
show("Pendidikan  'bisa'",  s_eb_n)
show("Pendidikan  'dapat'", s_ed_n)


# ── CI overlap check ──────────────────────────────────────
section("PERBANDINGAN CI & INTERPRETASI")

def overlap(a, b):
    return a["ci_lo"] <= b["ci_hi"] and b["ci_lo"] <= a["ci_hi"]

pairs = [
    ("'bisa'  (raw)",   s_lb,   s_eb),
    ("'dapat' (raw)",   s_ld,   s_ed),
    ("'bisa'  (norm)",  s_lb_n, s_eb_n),
    ("'dapat' (norm)",  s_ld_n, s_ed_n),
]
for label, a, b in pairs:
    ov = overlap(a, b)
    print(f"  {label:<22}  Ling [{a['ci_lo']:>6.2f},{a['ci_hi']:>6.2f}]"
          f"  Edu [{b['ci_lo']:>6.2f},{b['ci_hi']:>6.2f}]"
          f"  Overlap: {'YA' if ov else 'TIDAK'}")


# ═══════════════════════════════════════════════════════════
#  SAVE JSON
# ═══════════════════════════════════════════════════════════

def ser(s):
    """Make stats dict JSON‑serialisable."""
    return {k: (v if not isinstance(v, (list, np.floating)) else
                [float(x) for x in v] if isinstance(v, list) else float(v))
            for k, v in s.items()}

results = {
    "n_per_corpus": 50,
    "linguistik": {
        "bisa_raw":  ser(s_lb),  "dapat_raw":  ser(s_ld),
        "bisa_norm": ser(s_lb_n),"dapat_norm": ser(s_ld_n),
        "texts": [{"file": t["file"], "words": t["word_count"],
                   "bisa": t["bisa"], "dapat": t["dapat"]}
                  for t in ling],
    },
    "pendidikan": {
        "bisa_raw":  ser(s_eb),  "dapat_raw":  ser(s_ed),
        "bisa_norm": ser(s_eb_n),"dapat_norm": ser(s_ed_n),
        "texts": [{"file": t["file"], "words": t["word_count"],
                   "bisa": t["bisa"], "dapat": t["dapat"]}
                  for t in edu],
    },
}
json_path = os.path.join(STATS, "analysis_results.json")
with open(json_path, "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
print(f"\n  Saved  {json_path}")


# ═══════════════════════════════════════════════════════════
#  VISUALISATIONS
# ═══════════════════════════════════════════════════════════

section("GENERATING VISUALISATIONS")

# ── helper ────────────────────────────────────────────────
def save(fig, name):
    p = os.path.join(OUT, name)
    fig.savefig(p)
    plt.close(fig)
    print(f"    Saved  {p}")


# ──────────────────────────────────────────────────────────
# CHART 1 — Bar chart:  total raw frequency per corpus
# ──────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(8, 5))
x = np.arange(2)
w = 0.32
bars1 = ax.bar(x - w/2, [sum(ling_bisa), sum(edu_bisa)],
               w, label='"bisa"', color=C_BISA, edgecolor="white", linewidth=.6, zorder=3)
bars2 = ax.bar(x + w/2, [sum(ling_dapat), sum(edu_dapat)],
               w, label='"dapat"', color=C_DAPAT, edgecolor="white", linewidth=.6, zorder=3)
ax.set_xticks(x)
ax.set_xticklabels(["Linguistik\n(50 teks)", "Pendidikan\n(50 teks)"])
ax.set_ylabel("Total Frekuensi")
ax.set_title("Total Frekuensi Kata  \"bisa\"  vs  \"dapat\"  per Korpus", pad=14)
ax.legend(framealpha=.85)
ax.grid(axis="y", zorder=0)
ax.bar_label(bars1, padding=3, fontsize=10, fontweight="bold", color=C_BISA)
ax.bar_label(bars2, padding=3, fontsize=10, fontweight="bold", color=C_DAPAT)
fig.tight_layout()
save(fig, "01_total_frequency.png")


# ──────────────────────────────────────────────────────────
# CHART 2 — Grouped bar:  Mean ± MoE  (raw count, n=50)
# ──────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(9, 5))
labels = ["Ling 'bisa'", "Ling 'dapat'", "Edu 'bisa'", "Edu 'dapat'"]
means  = [s_lb["mean"], s_ld["mean"], s_eb["mean"], s_ed["mean"]]
moes   = [s_lb["moe"],  s_ld["moe"],  s_eb["moe"],  s_ed["moe"]]
colors = [C_BISA, C_DAPAT, C_BISA, C_DAPAT]
x = np.arange(len(labels))
bars = ax.bar(x, means, 0.55, yerr=moes, capsize=6,
              color=colors, edgecolor="white", linewidth=.6,
              error_kw=dict(elinewidth=1.8, capthick=1.8, color=C_TEXT), zorder=3)
ax.set_xticks(x)
ax.set_xticklabels(labels, fontsize=10)
ax.set_ylabel("Mean Frekuensi (raw count)")
ax.set_title("Mean ± Margin of Error  (95 % CI,  n = 50)", pad=14)
ax.grid(axis="y", zorder=0)
# annotate mean ± moe
for i, (m, e) in enumerate(zip(means, moes)):
    ax.text(i, m + e + 0.4, f"{m:.1f}",
            ha="center", va="bottom", fontsize=10, fontweight="bold", color=C_TEXT)
fig.tight_layout()
save(fig, "02_mean_moe_raw.png")


# ──────────────────────────────────────────────────────────
# CHART 3 — Grouped bar:  Mean ± MoE  (normalised /1000w)
# ──────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(9, 5))
means_n = [s_lb_n["mean"], s_ld_n["mean"], s_eb_n["mean"], s_ed_n["mean"]]
moes_n  = [s_lb_n["moe"],  s_ld_n["moe"],  s_eb_n["moe"],  s_ed_n["moe"]]
bars = ax.bar(x, means_n, 0.55, yerr=moes_n, capsize=6,
              color=colors, edgecolor="white", linewidth=.6,
              error_kw=dict(elinewidth=1.8, capthick=1.8, color=C_TEXT), zorder=3)
ax.set_xticks(x)
ax.set_xticklabels(labels, fontsize=10)
ax.set_ylabel("Mean Frekuensi (per 1.000 kata)")
ax.set_title("Mean ± Margin of Error  Normalised  (95 % CI,  n = 50)", pad=14)
ax.grid(axis="y", zorder=0)
for i, (m, e) in enumerate(zip(means_n, moes_n)):
    ax.text(i, m + e + 0.05, f"{m:.2f}",
            ha="center", va="bottom", fontsize=10, fontweight="bold", color=C_TEXT)
fig.tight_layout()
save(fig, "03_mean_moe_normalised.png")


# ──────────────────────────────────────────────────────────
# CHART 4 — Box plot:  distribution across 50 texts
# ──────────────────────────────────────────────────────────
fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=False)

data_raw  = [ling_bisa, ling_dapat, edu_bisa, edu_dapat]
data_norm = [ling_bisa_n, ling_dapat_n, edu_bisa_n, edu_dapat_n]
bp_labels = ["Ling\n'bisa'", "Ling\n'dapat'", "Edu\n'bisa'", "Edu\n'dapat'"]
bp_colors = [C_BISA, C_DAPAT, C_BISA, C_DAPAT]

for ax, data, ylabel, title in [
    (axes[0], data_raw,  "Frekuensi (raw)",       "Distribusi Raw Count"),
    (axes[1], data_norm, "Frekuensi /1000 kata",  "Distribusi Normalised"),
]:
    bp = ax.boxplot(data, patch_artist=True, labels=bp_labels,
                    widths=0.5, showmeans=True,
                    meanprops=dict(marker="D", markerfacecolor=C_ACCENT,
                                   markeredgecolor="white", markersize=7),
                    medianprops=dict(color="white", linewidth=1.5),
                    whiskerprops=dict(color=C_TEXT),
                    capprops=dict(color=C_TEXT),
                    flierprops=dict(marker="o", markerfacecolor=C_TEXT,
                                    markersize=4, alpha=.6))
    for patch, color in zip(bp["boxes"], bp_colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.75)
        patch.set_edgecolor("white")
    ax.set_ylabel(ylabel)
    ax.set_title(title, pad=10)
    ax.grid(axis="y", zorder=0)

fig.suptitle("Distribusi Frekuensi  \"bisa\"  dan  \"dapat\"  (n = 50 per korpus)",
             fontsize=13, fontweight="bold", y=1.02)
fig.tight_layout()
save(fig, "04_boxplot.png")


# ──────────────────────────────────────────────────────────
# CHART 5 — Scatter: bisa vs dapat per text
# ──────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(8, 6))
ax.scatter(ling_bisa, ling_dapat, s=60, alpha=.7,
           color=C_LING, edgecolors="white", linewidth=.5, label="Linguistik", zorder=3)
ax.scatter(edu_bisa, edu_dapat, s=60, alpha=.7,
           color=C_EDU, edgecolors="white", linewidth=.5, label="Pendidikan", zorder=3)
ax.set_xlabel('Frekuensi  "bisa"')
ax.set_ylabel('Frekuensi  "dapat"')
ax.set_title('Hubungan Frekuensi  "bisa"  vs  "dapat"  per Teks', pad=14)
ax.legend(framealpha=.85)
ax.grid(zorder=0)
fig.tight_layout()
save(fig, "05_scatter_bisa_vs_dapat.png")


# ──────────────────────────────────────────────────────────
# CHART 6 — CI Forest plot (normalised)
# ──────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(9, 4.5))
items = [
    ("Ling 'bisa'",   s_lb_n, C_BISA),
    ("Ling 'dapat'",  s_ld_n, C_DAPAT),
    ("Edu 'bisa'",    s_eb_n, C_BISA),
    ("Edu 'dapat'",   s_ed_n, C_DAPAT),
]
y_pos = np.arange(len(items))
for i, (lbl, s, col) in enumerate(items):
    ax.errorbar(s["mean"], i, xerr=s["moe"], fmt="o", color=col,
                ecolor=col, elinewidth=2.5, capsize=8, capthick=2,
                markersize=9, markeredgecolor="white", markeredgewidth=1.2, zorder=3)
    ax.text(s["ci_hi"] + 0.05, i + 0.15,
            f"Mean={s['mean']:.2f}  CI=[{s['ci_lo']:.2f},{s['ci_hi']:.2f}]",
            fontsize=9, color=C_TEXT)
ax.set_yticks(y_pos)
ax.set_yticklabels([it[0] for it in items], fontsize=11)
ax.set_xlabel("Frekuensi per 1.000 kata")
ax.set_title("Forest Plot — 95 % Confidence Interval  (Normalised,  n = 50)", pad=14)
ax.invert_yaxis()
ax.grid(axis="x", zorder=0)
fig.tight_layout()
save(fig, "06_forest_plot_ci.png")


# ──────────────────────────────────────────────────────────
# DONE
# ──────────────────────────────────────────────────────────
section("SELESAI")
print(f"  Semua hasil disimpan di:  {OUT}")
print(f"  Data JSON di:             {json_path}")
print()

