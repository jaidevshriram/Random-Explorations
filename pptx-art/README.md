# PPTX Art — teaching a small LLM to draw in real PowerPoint

A post-trained **Qwen3-0.6B** that makes art in PowerPoint **by using PowerPoint's own drawing
tools**, the way a person would: it adds a background, then shapes, freeforms and groups,
one step at a time. After every step it reads a report (new shape ids, errors, warnings such
as "#10 is entirely off the slide") and fixes what went wrong before carrying on.

The output is a `.pptx` made of native, editable shapes (no embedded images) plus a VBA macro
(`.bas`) that replays the same tool calls inside desktop PowerPoint.

Showcase video: [`video/pptx_art.mp4`](video/pptx_art.mp4)

## How it draws

The model sees the tool list in its system prompt and emits Qwen3-style tool calls. A step
usually draws one thing, e.g. the frog in "make a frog on a lily pad" (held-out test prompt,
round-4 model, unedited):

```
{"name":"begin_group","arguments":{"x":433,"y":487,"scale":1.17}}
{"name":"add_shape","arguments":{"type":"oval","left":-67,"top":-108,"width":54,"height":38,"fill":"#5aa845","rotation":22}}
{"name":"add_shape","arguments":{"type":"oval","left":33,"top":-108,"width":54,"height":38,"fill":"#5aa845","rotation":338}}
...                                     (26 shapes: body, eyes, cheeks, legs, lily pad)
report:  ok #36
         warning: a group is still open (call end_group)
{"name":"end_group","arguments":{}}     <- the model reads the warning and closes the group
report:  ok group #37 of #11-#36 spans (310.1, 299.8) to (534.8, 491.7)
{"name":"finish","arguments":{}}
```

| Tool | PowerPoint equivalent |
|---|---|
| `set_background(fill)` | `Slide.Background.Fill` |
| `add_shape(type, left, top, width, height, …)` | `Shapes.AddShape(msoShape…)` — 33 preset types (oval, star5, moon, cloud, wave, block_arc …) |
| `add_freeform(path, …)` | `Shapes.BuildFreeform(…).AddNodes(…).ConvertToShape` |
| `add_line`, `add_textbox` | `Shapes.AddLine`, `Shapes.AddTextbox` |
| `begin_group(x, y, scale, [flip])` … `end_group()` | `Shapes.Range(Array(…)).Group`, then scale and move the group |
| `move_shape(id, left, top)`, `delete_shape(id)` | `Shape.Left/Top`, `Shape.Delete` |
| `finish()` | done |

Format arguments map to shape properties: solid or gradient `fill` with alpha, `line`,
`rotation`, `flip`, `adjust` (preset handles), `glow`, `soft_edge`, `shadow`.

**The environment** (`pptart/tools.py`) keeps the slide state. Every call returns `ok #id` or
`error: …` (e.g. bad JSON, unknown shape type, a group already open). Each step's report ends
with warnings about problems that are visible in the slide:
- a shape that is entirely off the slide
- a new shape that covers the whole slide and hides the art behind it
- a group left open

`Session.save()` writes the `.pptx`. `pptart/vba.py` writes the macro:
- it maps each successful call to the matching PowerPoint object-model call;
- to use it, paste it into PowerPoint's VBA editor (Alt+F11), then run `DrawArt`;
- **it has not been run in desktop PowerPoint**, because none is available here; the `.pptx` is the reference output.

**Groups are drawn in local coordinates.** Inside `begin_group(x, y, scale)` the model draws the
object around (0, 0), e.g. a frog about 150 points wide. The group is then scaled and placed with
(0, 0) at (x, y). The model never has to work out absolute slide coordinates for an eye or a
window, and this was the single biggest quality lever in every round.

## Options explored

| Option | Verdict |
|---|---|
| Raw slide XML (DrawingML) | ~7.1x more tokens per artwork (7,669 vs 1,077), mostly boilerplate |
| python-pptx code | Verbose, needs a sandbox, and the API exposes no gradients, glow or soft edges |
| SVG, then convert | Produces a picture, not editable PowerPoint shapes |
| Compact shape language compiled to `.pptx` (rounds 1–2) | Worked well, but it is a converter: the model writes a file in one shot and never uses PowerPoint's tools or sees the result |
| **Step-by-step PowerPoint tool calls** (rounds 3–4, current) | The model drives PowerPoint's shape commands, reads a report after every step and repairs mistakes; the calls replay in real PowerPoint as a macro |

The shape language from rounds 1–2 (`pptart/dsl.py`) is still used internally. Every tool call
is validated by it, and the training artworks are written in it. It is described in
[the round-1/2 section](#rounds-12-one-shot-shape-language) below.

## Dataset

There is no dataset of PowerPoint art, so it is built in two stages.

**1. Artworks.** Every example is a correct artwork with a matching caption:
- **76 procedural generators** in `pptart/gen/`, each randomised in composition, palette, time of day and style:
  - famous-art homages (17)
  - abstract and design styles (11)
  - animals (11), built on a shared "rig" of body parts
  - still life (11)
  - seasonal scenes (7)
  - space (7)
  - compositional scenes (4): a character, an object and a background combined, e.g. "a penguin next to a snowman under the aurora"
  - retro, city, sea and landscape (8)
- **Famous paintings, fitted with native shapes.** `paintings/fit.py` approximates a public-domain painting with 40–60 translucent ellipses and triangles, using greedy hill-climbing with closed-form colour selection.
  - The catalog has 50 paintings; 45 images were fetched from Wikimedia.
  - Modern artists still under copyright appear only as described styles (e.g. "bauhaus poster", "Mondrian-style grid"), never as copied works.

**2. Tool-calling sessions** (`build_tool_dataset.py`). Each artwork becomes a conversation:
- **Steps:** the background comes first, then one step per object (`begin_group`, its parts, `end_group`) or per run of up to 6 plain shapes.
- **Reports:** every session is replayed through the live environment, so the reports in the training data are exactly what the model will see at test time.
- **Injected mistakes:** a share of sessions get one mistake that the next step repairs. The mistaken call is masked out of the loss, so the model learns to fix mistakes, not to make them.

  | Mistake | Fix the model learns |
  |---|---|
  | invalid argument | re-issue the call correctly |
  | malformed JSON | re-issue the call |
  | shape pushed off the slide | `move_shape` |
  | several shapes off the slide | one `move_shape` each |
  | full-slide shape hiding the art | `delete_shape` |
  | group left open | `end_group` |

| Round | Data | Size | Notes |
|---|---|---|---|
| 1 | `data/` | 3,225 artworks, 3.14 M tokens | one-shot shape language, flat coordinates |
| 2 | `data3/` | 2,400 artworks, 2.42 M tokens | 995 use groups; 800 compositional scenes; 100 painting fits |
| 3 | `data_tools/` | 1,100 sessions | tool calls; groups via `group(first, last)` + `place_group(id)` (see below); 35% with a mistake |
| 4 | `data_tools4/` | 700 sessions, 1.71 M tokens | `begin_group`/`end_group`; 40% with a mistake, weighted to multi-shape fixes and bad JSON |

## Training

All training ran on a **4-core CPU** (bf16 with AMX, 15 GB RAM); there is no GPU in the container.
- **Model:** Qwen3-0.6B with LoRA (r=64, alpha=128, all linear layers, 40 M trainable params).
- **Memory:** gradient checkpointing, plus a chunked-vocab cross-entropy so the 151k-way logits never materialise.
- **Robustness:** every stage resumes from its last checkpoint. The container restarted several times during the runs, and the agent evaluation saves its state after every round.

| Run | Init | Steps | LR | Val loss | CPU time |
|---|---|---|---|---|---|
| Round 1, shape language | base | 403 | 2e-4 | 0.667 | ~13 h for rounds 1–2 |
| Round 2, grouped shape language | round 1 | 300 | 1e-4 | 0.920 → 0.468 | (included above) |
| Round 3, tool calls | round 2 | 137 | 1.5e-4 | → 0.354 | ~5.7 h |
| Round 4, tool calls, begin/end group | round 3 | 87 | 1.2e-4 | 0.359 → 0.328 | ~4.8 h |

Val losses are on each round's own val set, so they are not comparable across rounds.

## Results

Both tool rounds ran as a **live agent loop**:
- **Prompts:** 24 held-out and 24 novel prompts, one sample each.
- **Limits:** up to 40 steps, 1,400 new tokens per step and 5,000 tokens of context.
- **Valid:** the slide renders, has at least 3 shapes and ends with no unresolved warnings.

![tool-calling results](video/results_tools.png)

| Model (held-out / novel) | Valid | Finished by itself | Tool calls that error | Left with unfixed warnings | Shapes | CLIP, first sample |
|---|---|---|---|---|---|---|
| Round 3 | 54% / 42% | 83% / 67% | 8.1% / 2.0% | 42% / 54% | 28 / 40 | 23.4 / 21.3 |
| **Round 4** | **92% / 83%** | **96% / 88%** | **0% / 0.1%** | **8% / 17%** | 32 / 32 | **23.9 / 21.7** |
| Round 2, one-shot shape language (for reference) | 93% / 83%\* | – | – | – | 31 / 33 | 25.1 / 21.9 |

\*Round 2's "valid" means every line parsed, a slightly different test.

**What round 3 taught us:**
- **Grouping by id did not work.** Round 3 grouped objects with `group(first_id, last_id)` and then `place_group(id)`, so the model had to predict shape ids it had not yet been told. Almost every `place_group` call failed, and only 7 of 48 test pictures used a group, so most pictures had a background and no subject. `begin_group … end_group` needs no ids, and round 4 uses groups in 15 of 48 pictures.
- **It fixed only one warning per step.** When several shapes were off the slide, round 3 fixed one (often by copying the coordinates from the warning) and ignored the rest. Round 4's data has many multi-shape fixes. Its unfixed-warning rate fell from about half the slides to about one in eight.

**What works now:**
- **Reliable tool use:** almost every slide is valid, with no tool errors.
- **Self-correction:** the model closes forgotten groups and moves stray shapes back.
- **Pictures:** backgrounds, skies and palettes are strong. Characters drawn as groups are coherent: frogs, foxes, penguins, owls, cabins.

**What still fails:**
- **Subject substitution.** On subjects it is unsure of, the model draws one it knows: "a whale under a full moon" came out as a penguin in a scarf, and "a sleepy cat" as a snowy cabin.
- **No better at matching prompts.** CLIP barely moved from round 3 and is still slightly below the round-2 one-shot model. The tool format costs context: every report line is in the prompt, and the model sees no image.
- **Repeating a failed fix.** Occasionally the model copies the warning's coordinates into `move_shape`, gets the same warning back and repeats the move until it hits the step limit ("a cherry blossom tree in spring").

**Metrics:**
- **CLIP score:** ViT-B/16 similarity between the prompt and the LibreOffice render. CLIP gives even an almost-empty slide about 20, so CLIP gaps understate how different the pictures look.
- **Prompts:**
  - *Held-out:* 24 val prompts from the round-1 split.
  - *Novel:* 24 hand-written prompts in `prompts_novel.txt`.

## Rounds 1–2: one-shot shape language

Before tool calling, the model wrote a whole artwork in one shot, as a compact language with one
shape per line, and `pptart/dsl.py` compiled it to DrawingML.

```
bg lin(90,#935a97,#c69382,#f7ca6e)
ell 820 84 39 39 fill=#f8cc6e glow=19,#f8cc6e@55
group 358 485 2.24                 # a log cabin, drawn in its own local frame
rect -47.5 -57 95 57 fill=#a0522d
tri -59 -100 118 44 fill=#5d4037
end
```

| Model | Zero-error slides (held-out / novel) | Shapes | CLIP first | CLIP best of n |
|---|---|---|---|---|
| Qwen3-0.6B prompted with the language spec | 50% / 40% | 5.1 / 2.2 | 21.1 / 21.3 | 23.7 / 21.7 (n=2) |
| Round 1 | 89% / 89% | 28.0 / 36.4 | 24.1 / 21.4 | 27.3 / 24.2 (n=4) |
| Round 2 | 93% / 83% | 30.7 / 33.1 | 25.1 / 21.9 | 27.8 / 25.1 (n=4) |
| Dataset art (target) | 100% | 27.1 | 32.7 | – |

![results](video/results.png)

## Usage

The trained LoRA adapters (`runs/sft_tools4/final`, a 160 MB file) are not committed. To rebuild them:
1. Run `build_dataset.py`, then `run_train.sh` and `run_train2.sh` (rounds 1–2).
2. Build the tool data with `build_tool_dataset.py`.
3. Run `run_pipeline3.sh`, then `run_pipeline4.sh` (rounds 3–4, plus evals).

```bash
pip install torch transformers peft python-pptx pillow   # + LibreOffice for PNG renders
python agent.py --adapter runs/sft_tools4/final --out out/agent "a frog on a lily pad under a crescent moon"
# -> out/agent/<prompt>_0.pptx  (+ .txt transcript, + .bas PowerPoint macro)
```

| Script | What it does |
|---|---|
| `pptart/tools.py` | the PowerPoint tool environment (state, reports, warnings) |
| `pptart/vba.py` | export a session as a PowerPoint VBA macro |
| `agent.py` | run the model in the tool loop (batched, resumable) |
| `build_tool_dataset.py` | artworks → tool-calling sessions with injected mistakes |
| `train.py` | LoRA SFT (segment-masked loss) |
| `eval_agent.py`, `plot_tools.py` | agent evaluation and its chart |
| `build_dataset.py`, `generate.py`, `eval.py`, `plot_results.py` | rounds 1–2 (one-shot) |
| `video/make_video.py` | the narrated showcase |

## Caveats and next steps

- **Not opened in Microsoft PowerPoint.** The `.pptx` files were checked with LibreOffice Impress and python-pptx. The VBA macro was written against the documented object model but never run in PowerPoint.
- **Small model, small compute.** A 0.6B model trained for about 24 CPU-hours across four rounds. The obvious next step is a bigger base model (Qwen3-4B/8B) on GPUs, e.g. on Modal.
- **Possible visual feedback.** Today the model sees only text reports. Adding a rendered thumbnail of the slide to each report (with a vision-language model) would let it notice the substituted subject and fix composition, not just geometry.
- **Possible RL stage.** Tool use is now reliable, so the next step is an RL stage (GRPO) on the live environment, with a reward for CLIP or aesthetic score and penalties for unresolved warnings. This targets the weak spot: matching the prompt.
