# PPTX Art — teaching a small LLM to make art in real PowerPoint

A post-trained **Qwen3-0.6B** that turns a text prompt ("a fox under the northern lights",
"Starry Night as a slide") into a **real `.pptx` file built from native, editable PowerPoint
shapes**: ellipses, preset stars and clouds, freeform paths, gradients, transparency,
glow, soft edges and grouped objects. There are no embedded images; every brushstroke can be
clicked, recoloured and moved in PowerPoint.

Showcase video: [`video/pptx_art.mp4`](video/pptx_art.mp4)

## Options explored

| Option | What the model would emit | Verdict |
|---|---|---|
| Raw slide XML (DrawingML) | `<p:sp><p:spPr><a:prstGeom …>` | ~7.1x more tokens per artwork (7,669 vs 1,077 on average); mostly boilerplate a 0.6B model would spend its capacity on |
| python-pptx code | Python that calls the pptx API | Verbose, needs a sandbox to run, and the API exposes no gradients, glow or soft edges |
| SVG, then convert | `<path d=…>` | No faithful SVG→native-shape converter; you end up with a picture, not editable shapes |
| **Compact DSL → compiler** (chosen) | one shape per line | Short, easy to validate line by line, maps 1:1 to native DrawingML including effects |

## The PPTArt DSL

The canvas is 960 x 540 and 1 unit = 1 pt, i.e. a 16:9 slide. Shapes are written back to front, one per line.
`pptart/dsl.py` compiles the DSL to a `.pptx`. Each line becomes a `prstGeom` or `custGeom` shape with
solid or gradient fills, alpha, outlines, rotation, glow, soft edges and shadow.

```
bg lin(90,#935a97,#c69382,#f7ca6e)
ell 820 84 39 39 fill=#f8cc6e glow=19,#f8cc6e@55
ell 425 855 1150 420 fill=lin(90,#915897,#753c99:40)
group 358 485 2.24                 # a log cabin, drawn in its own local frame
rect -47.5 -57 95 57 fill=#a0522d
tri -59 -100 118 44 fill=#5d4037
ell 23 -109.5 5 5 fill=#e8edf5@60  # chimney smoke
end
```

**Groups.** `group X Y S [flip=h] … end` was added in round 2. Shapes inside a group use
small local coordinates centred on the object, and the compiler places them at `(X, Y)`,
scaled by `S`, optionally mirrored. The output is a PowerPoint group (`grpSp`), so an
object moves and resizes as one unit. This made the biggest quality difference.
In round 1 the model had to work out absolute slide coordinates for every ear and window,
and its animals and objects fell apart. With groups it only has to draw "a cabin" once and place it.

## Dataset

The training data is synthetic, but every example is a correct artwork:

- **76 procedural generators** in `pptart/gen/`, each randomised in composition, palette, time of day and style, with captions written to match:
  - famous-art homages (17)
  - abstract and design styles (11)
  - animals (11), built on a shared "rig" of body parts
  - still life (11)
  - seasonal scenes (7)
  - space (7)
  - compositional scenes (4): a character, an object and a background combined, e.g. "a penguin next to a snowman under the aurora"
  - retro, city, sea and landscape (8)
- **Famous paintings, fitted with native shapes**: `paintings/fit.py` approximates a public-domain painting with 40–60 translucent ellipses and triangles. It uses greedy hill-climbing with closed-form colour selection, on a 50-painting catalog with 45 images fetched from Wikimedia. Modern artists still under copyright appear only as described styles (e.g. "bauhaus poster", "Mondrian-style grid"), never as copied works.

Every example is parsed, its length checked against the token budget, and deduplicated (`build_dataset.py`).

| Round | Examples | DSL tokens | Notes |
|---|---|---|---|
| 1 (`data/`) | 3,225 | 3.14 M | flat absolute coordinates |
| 2 (`data3/`) | 2,400 | 2.42 M | 995 use groups; 800 compositional scenes; 100 painting fits |

## Training

The only compute available was a **4-core CPU** (bf16 with AMX, 15 GB RAM); there is no GPU in the container.

- **Model:** Qwen3-0.6B with LoRA (r=64, alpha=128, all linear layers, 40 M trainable params).
- **Memory:** gradient checkpointing, plus a chunked-vocab cross-entropy so the 151k-way logits never materialise for the full sequence.
- **Robustness:** an auto-resume loop (`run_train.sh`, `run_train2.sh`) restarts from the last checkpoint after any crash.

| Run | Init | Steps | LR | Val loss |
|---|---|---|---|---|
| Round 1 | base | 403 (1 epoch) | 2e-4 | 0.667 (on `data/val`) |
| Round 2 | round-1 adapter | 300 (1 epoch) | 1e-4 | 0.920 → 0.468 (on `data3/val`) |

The two val losses are on different val sets and are not directly comparable. The round-2
loss starts high because the grouped format is new to the model.

## Results

| Model | Zero-error slides (held-out / novel) | Shapes per slide | CLIP, first sample | CLIP, best of n | n |
|---|---|---|---|---|---|
| Qwen3-0.6B, prompted with the DSL spec | 50% / 40% | 5.1 / 2.2 | 21.1 / 21.3 | 23.7 / 21.7 | 2 |
| Fine-tuned, round 1 | 89% / 89% | 28.0 / 36.4 | 24.1 / 21.4 | 27.3 / 24.2 | 4 |
| Fine-tuned, round 2 | 93% / 83% | 30.7 / 33.1 | 25.1 / 21.9 | 27.8 / 25.1 | 4 |
| Dataset art (target) | 100% / – | 27.1 / – | 32.7 / – | – / – | – |

Every cell shows held-out / novel. The base model mostly copies the example in its instructions, or returns a slide that is one solid colour. Its CLIP scores stay near 21 because CLIP gives even almost-empty slides about 20, so CLIP gaps understate how different the outputs look. Round 2 beats round 1 on every score except the zero-error rate on novel prompts. Most of round 2's broken lines are mismatched `group`/`end` markers. Broken lines are skipped by the compiler, so every sample still produces a usable `.pptx`.

**What works:** famous-art homages (Starry Night, the Great Wave, the Scream), skies, palettes, design styles, fireworks, and since round 2, coherent characters such as penguins, cabins, bears and owls. **What fails:** on unfamiliar subjects the model often substitutes one it knows, e.g. a bear for a fox or a penguin for a coffee cup. Rockets, whales and UFOs often come out empty.

![results](video/results.png)

The video uses best-of-4 samples. Showcase artworks are in `video/assets/*.art`; compile any of them with `compile_dsl`.

**Metrics:**
- **Zero-error:** every line parses, the file compiles to a `.pptx` and renders, and it has at least 3 shapes.
- **CLIP score:** ViT-B/16 similarity between the prompt and the LibreOffice render. Shown for the first sample, and for best-of-n, where `generate.py --rerank` keeps the top-scoring sample.

**Prompt sets:**
- **Held-out:** 24 val prompts from the round-1 split. Prompts are templated, so 5 of the 24 prompt strings also appear in round-2 training, though with different artworks.
- **Novel:** 24 hand-written prompts in `prompts_novel.txt` that no generator emits verbatim.
- **Ground truth:** the dataset's own artworks for the held-out prompts, as an upper reference.

## Usage

The trained LoRA adapters (`runs/sft3/final`, a 160 MB adapter file) are not committed. To reproduce them, run `build_dataset.py`, then `run_train.sh`, then `run_train2.sh`. Run `run_pipeline.sh` for the evaluations and showcase.


```bash
pip install torch transformers peft python-pptx pillow   # + LibreOffice for PNG renders
python generate.py --adapter runs/sft3/final --n 4 --rerank --out out/ "a fox under the northern lights"
# -> out/a-fox-under-the-northern-lights_{0..3}.pptx (+ .png, + .art DSL source)

python -c "from pptart.dsl import compile_dsl; compile_dsl(open('my.art').read(), 'my.pptx')"
```

Other scripts:

| Script | What it does |
|---|---|
| `build_dataset.py` | sample generators into JSONL |
| `train.py` | LoRA SFT |
| `eval.py` | validity and CLIP evaluation |
| `plot_results.py` | the results chart |
| `video/make_video.py` | the narrated showcase |
| `video/impress_shot.py` | screenshot of a deck open in Impress |

## Caveats and next steps

- **Not opened in Microsoft PowerPoint:** files were checked with LibreOffice Impress (render and GUI) and python-pptx, not desktop PowerPoint or an XSD schema.
- **Small model, small compute:** a 0.6B model trained on one 4-core CPU for about 13 hours across two rounds. The obvious next step is a bigger base (Qwen3-4B or 8B) on GPUs, e.g. on Modal.
- **Possible RL stage:** an RL stage (GRPO) that rewards CLIP or aesthetic scores directly, now that validity is near-solved.
- **CLIP is a crude judge** of art quality. It rewards recognisable subjects more than composition.
