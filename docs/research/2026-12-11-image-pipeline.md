# Image-generation studio: anime and cinematic art pipeline

Agent: Claude · Date: 2026-12-11 · Task: T-038 · Owner direction: professional anime and cinematic artwork from a dedicated image-generation pipeline; code orchestrates, composites, edits, subtitles and renders, but does not illustrate characters.

Labels: **Verified** (publisher's own page: model cards and licence files read through the Hugging Face API, provider pricing pages) · **Reported** (third party) · **Assumption** · **Measured** (run here: 4-core Intel Xeon with AMX bf16, 15 GB RAM, no GPU).

## Summary

- **This supersedes the code-drawn route for characters** (owner, 2026-12-11). DEC-014 had rejected AI video generation; the owner now directs AI image and image-to-video generation (DEC-022). Voice cloning of real people stays rejected.
- **A working generate → assess → regenerate loop exists** (`prototypes/studio/`). Measured: Animagine XL 4.0 (commercial use allowed) runs on this CPU at about 7.4 s per step, so about 3.5 minutes per 832×1216 image. That's fine for concept art and far too slow for episodes. A rented RTX 4090 does the same in seconds (Assumption from common reports; to be measured).
- **Automatic quality assessment runs on CPU** with MIT-licensed ONNX models: an anime aesthetic score, a tagger that checks the prompt was followed, head and hand detection, a blur check, a character-identity distance (CCIP), and an originality check that fails any image the tagger recognises as an existing character.
- **Identity across scenes** comes from three layers. A curated character sheet is the reference. A small character LoRA (fine-tune) is trained on that sheet. Every frame is checked against the reference with CCIP. Reference-editing models (Qwen-Image-Edit-2511, Apache 2.0) handle poses and scenes without training.
- **Image-to-video**: Wan 2.2 (Apache 2.0) is the commercially safe open model. Wan2.2-Animate-2 (Apache 2.0, August 2026) can drive a character from a performance video. Newer open video models with audio (MiniMax H3, LTX-2.5, Vidu S3) carry revenue-gated community licences and need large GPUs.
- **Oracle Always Free has no GPU.** Oracle stays the orchestrator, renderer and QA host. GPU work goes to free allowances first (Modal $30 a month of credit, verified on Modal's pricing page) and then to rented GPUs by the hour, under a monthly cap the owner sets.
- **Estimated cost per 60 s episode** (Assumption, to be measured in Phase 0): $0.30–$1 on an hourly rented GPU, within Modal's free credit for roughly 10–30 episodes a month, or $5–$15 on per-call hosted APIs.

## 1. Models: what is good and what we may use

Licences below were read from each publisher's model card through the Hugging Face API on 2026-12-11 (**Verified**). "Commercial OK" means the licence permits commercial use of the model and its outputs, subject to its use restrictions. Quality notes are **Reported** unless measured.

### Still images (anime and cinematic)

| Model | Licence | Commercial | Strength | Hardware |
| --- | --- | --- | --- | --- |
| Animagine XL 4.0 Opt (SDXL) | CreativeML Open RAIL++-M | Yes | Anime specialist; Danbooru tag prompts; huge LoRA and ControlNet ecosystem | 8 GB+ GPU; runs on CPU (measured) |
| Illustrious XL v2.0 (SDXL) | CreativeML OpenRAIL-M | Yes (v1.0 has its own licence: check) | Top-tier anime quality and the base of most anime fine-tunes | 8 GB+ GPU |
| NoobAI-XL 1.1 | Fair AI Public License 1.0-SD | **Restricted** (closed monetised derivatives prohibited; read before use) | Often rated the best anime checkpoint | 8 GB+ GPU |
| Qwen-Image / Qwen-Image-2512 (20B) | Apache 2.0 | Yes | Strong prompt following, text in images, cinematic scenes | 24 GB+ with quantisation |
| Qwen-Image-Edit-2509 / 2511 | Apache 2.0 | Yes | Reference editing with 1–3 input images: same character in a new pose, scene or outfit | 24 GB+ with quantisation |
| Qwen-Image-2.1 | Qwen Research License | **No** (research only) | Newer, RGBA layers | — |
| Z-Image / Z-Image-Turbo (6B) | Apache 2.0 | Yes | Fast (8 steps), high quality; anime fine-tunes exist (e.g. Z-Anime, Apache 2.0) | 16 GB |
| FLUX.2 [klein] 4B | Apache 2.0 | Yes | Multi-reference generation, small | 12–16 GB (reported) |
| FLUX.2 [dev], FLUX.1 Kontext [dev], FLUX 3 klein, Ideogram 4.6 dev | Non-commercial or "kommunity" licences | **No, or check** | Excellent consistency | — |
| MiniMax-H3-Image | Community licence: free under $1M annual revenue; must display "MiniMax-H3-Image" in commercial products | Conditional | Frontier quality | ~135 GB of weights; multi-GPU |
| Krea-2 | Krea-2 community licence (gated) | Check | Photographic and cinematic | — |

**Recommendation:** Illustrious XL v2.0 or Animagine XL 4.0 for anime characters (with a character LoRA), Qwen-Image-Edit-2511 for reference-based variations and scene composition, and Z-Image for cinematic backgrounds. All are open, commercially usable and run on one 24 GB GPU.

### Image-to-video and character animation

| Model | Licence | Commercial | Use | Hardware |
| --- | --- | --- | --- | --- |
| Wan 2.2 I2V A14B / TI2V 5B | Apache 2.0 | Yes | Animate a keyframe 3–5 s; first-and-last-frame control | 5B on a 24 GB GPU; A14B needs offloading or 48–80 GB |
| Wan2.2-Lightning LoRAs (lightx2v) | Apache 2.0 | Yes | 4-step distillation: several times faster | — |
| Wan2.2-Animate-2 14B (Aug 2026) | Apache 2.0 | Yes | Character animation driven by a performance video (act a scene, the anime character copies it) | 24 GB+ with offload |
| Wan2.2-S2V 14B, InfiniteTalk | Apache 2.0 | Yes | Speech-driven talking shots (lip sync from audio) | 24 GB+ |
| Index-AniSora (Bilibili) | Apache 2.0 | Yes (RLHF variant needs a request form) | Anime-specialised video | 24 GB+ |
| LTX-2 / LTX-2.5 | LTX-2.x community licence | Free under $10M revenue (reported) | Video with audio | 16–32 GB with quantisation (reported) |
| MiniMax H3 | Community licence: free under $20M revenue; display "MiniMax H3" in commercial products | Conditional | Omni-reference (up to 9 images), video with stereo audio, 4–15 s, 768p to 2K | Multi-GPU |
| Vidu S3 | Community licence with territory and revenue limits | Conditional | Real-time avatar and lip sync | Multiple GPUs |
| HunyuanVideo 1.5 | Tencent Hunyuan Community | Territory limits (reported: excludes EU, UK, South Korea) | General video | — |
| Wan 3.0 | Not released as open weights (reported) | API only | — | — |

**Recommendation:** Wan 2.2 I2V with Lightning LoRAs for motion shots, Wan2.2-Animate-2 for acted character shots, and Wan2.2-S2V or InfiniteTalk only for close-up talking shots. Everything else stays 2.5D in Remotion: camera, parallax and lighting on generated layers, with mouth shapes inpainted once per character. This keeps GPU minutes, and therefore cost, low.

## 2. Compute: free allowances, cheap rental and Oracle

| Option | Cost | Fit | Status |
| --- | --- | --- | --- |
| Oracle Always Free Arm (2 OCPU, 12 GB) | $0 | Orchestration, Remotion, TTS, QA models (ONNX has Arm builds). Not image generation: no GPU, and Arm cores lack AMX | Assumption that SDXL on 2 Arm cores takes 20+ min per image |
| This kind of x86 CPU with AMX | — | Concept art only: 3.5 min per image | Measured |
| **Modal Starter** | $30 of free compute a month, billed per second; L4 about $0.74/h, A10 about $0.99/h | Best free route for autonomous, scale-to-zero GPU jobs: roughly 40 L4-hours a month | Verified ([pricing](https://modal.com/pricing)); signup terms (card or not) to be checked by the owner |
| Cloudflare Workers AI | 10,000 Neurons a day free; FLUX.1 schnell (Apache 2.0) about 170–230 images a day | Backgrounds and drafts; no anime specialisation and no reference conditioning | Reported |
| Kaggle notebooks | About 30 GPU-hours a week free | Experiments and LoRA training by hand; not an unattended production service | Reported; terms for production use unclear |
| Vast.ai / RunPod Community (RTX 4090) | About $0.30–$0.50 an hour | Batch one episode per session; LoRA training | Reported (marketplace prices move daily) |
| Hosted APIs (fal.ai and similar) | Images about $0.03–$0.15; video about $0.05–$0.28 per second | Hard shots and fallbacks; simplest to integrate | Reported; prices shift monthly |
| Gemini image models | No free API tier (reported) | Paid only | Reported |

**Proposed plan:** Phase 0 uses Modal's free credit with ComfyUI or diffusers in a container, plus this machine for concept art. When volume grows, add an hourly RTX 4090 with a hard monthly cap ($10–$20, owner approval), and keep hosted APIs as a capped fallback for shots that fail QA twice.

## 3. Pipeline

```mermaid
flowchart TB
  A["Beat sheet (story engine, JSON)"] --> B["Shot list: framing, pose, lighting, mood, characters, location"]
  B --> C["Prompt builder (code): character tokens + LoRA, location bible, lighting and camera vocabulary"]
  C --> D["GPU worker: keyframes, backgrounds, expression and mouth variants<br/>Illustrious/Animagine + character LoRA · Qwen-Image-Edit for reference shots · ControlNet poses"]
  D --> E{"QA (CPU): aesthetic, prompt adherence, anatomy, blur,<br/>identity distance, originality"}
  E -- "below bar: new seeds, then prompt fix, then fallback model" --> D
  E -- pass --> F["Layering: cut-out character, background plate, depth"]
  F --> G["Motion: Wan 2.2 I2V or Animate-2 for chosen shots (video QA: per-frame identity, flicker)"]
  G --> H["Remotion: camera, lighting engine, mouths (Rhubarb), subtitles, sound mix"]
  H --> I["Owner approval, then publish"]
```

### Character identity

1. **Design**: generate candidates; the owner chooses; we generate a model sheet (turnaround, expressions, outfit details) from the chosen image with reference editing, then clean it up by hand. Human selection and editing also strengthen copyright (see section 5).
2. **Lock**: train a character LoRA on 20–40 curated sheet images. Kohya sd-scripts and ostris ai-toolkit are free tools. **Assumption:** 30–60 minutes on a rented 4090, under $1. Store the LoRA hash, reference sheet and prompt tokens in the identity lock (DEC-016, extended).
3. **Check**: every keyframe and sampled video frame is scored with CCIP against the reference sheet. Distance above the threshold (0.178 for the default model, from dghs-imgutils) means regenerate.

### Automatic quality assessment (implemented)

`prototypes/studio/qa.py` uses `dghs-imgutils` (MIT; CCIP weights under OpenRAIL, verified on the model card):

| Check | Model | Rule |
| --- | --- | --- |
| Aesthetic | Danbooru aesthetic model (`anime_dbaesthetic`) | Percentile; 45 % of the score |
| Prompt adherence | WD14 SwinV2 tagger | Share of required tags found; 35 % |
| Anatomy | Head and hand detectors (YOLO) | Expected head count; hands logged for review; 10 % |
| Sharpness | Laplacian variance | 10 % |
| Identity | CCIP | Hard fail above the threshold |
| Originality | WD14 character recogniser | Hard fail if any known character is recognised |

Planned additions: a vision-language judge for composition and hands (a local Qwen-VL on the GPU worker, or Claude vision for final checks only, to limit tokens), text and watermark detection, and video checks (per-frame identity, LPIPS flicker).

## 4. Measured so far

| Step | Result |
| --- | --- |
| Animagine XL 4.0 Opt load (bf16, CPU) | 4–6 s |
| One denoising step, 832×1216, CFG 5 | 7.4 s (4 cores, AMX) |
| One image, 26 steps | about 3.5 min |
| QA per image (first run downloads models) | see the concept-run log in `prototypes/studio/` |

Concept, Lotus and environment results are in [section 7](#7-results-narrator-concepts-v3-lotus-environments). Load time with IP-Adapter on a fresh host (weights downloaded) was 371 s; image time varied from 200 s to 560 s on different hosts of the same type.

## 5. Rights and platform policy

- **Model licences**: use only models marked "Yes" above for anything published. Record model, version, licence and LoRA for every image (the manifest does this).
- **Training data**: anime models are trained on large scraped image sets. Using them is common and their licences allow commercial use, but this is a legal grey area (Assumption). Mitigations: never prompt with artist names or existing character names, and run the originality check on every image.
- **Copyright in our art**: the US Copyright Office (January 2025 report) treats purely prompt-generated images as not protectable; human selection, arrangement and modification can be ([summary](https://www.reedsmith.com/en/perspectives/2025/02/copyright-office-anticipated-part-two-report-ai-addressing-copyrightability)). The Supreme Court declined *Thaler* on 2 March 2026 ([Morgan Lewis](https://www.morganlewis.com/pubs/2026/03/us-supreme-court-declines-to-consider-whether-ai-alone-can-create-copyrighted-works)). Reported. To protect the narrator as a brand asset, keep human authorship in the loop: owner choices, hand edits to the model sheet, and the written story.
- **YouTube**: AI use is allowed for monetisation. YouTube's own policy page lists "using AI to visualize a unique character and narrative you invented" as allowed, and makes mass-produced, template-like AI content ineligible ([policy](https://support.google.com/youtube/answer/1311392)). Verified. Realistic synthetic content must be disclosed; stylised anime is not realistic, but we would disclose AI use in descriptions anyway (proposal, T-016).

## 6. Risks

| Risk | Mitigation |
| --- | --- |
| Identity drift between shots | LoRA, reference editing, CCIP gate, owner review of the first episodes |
| Hands, anatomy and background errors | Detectors and a vision judge, regenerate; inpaint fixes |
| Video artefacts (morphing, flicker) | Short clips (2–4 s), first-and-last-frame control, per-frame QA; 2.5D for most shots |
| Costs creep | Hard monthly cap, per-episode cost ledger, free credit first |
| Licence changes or community-licence conditions | Prefer Apache 2.0 and RAIL++ models; record licence per asset |
| "Mass-produced AI" policy | Original stories, consistent invented characters, owner approval of every episode |

## 7. Results: narrator concepts v3, Lotus, environments

All images below were made on this CPU with Animagine XL 4.0 Opt, picked or rejected by the QA loop, and viewed by a person. Manifests with every score: `prototypes/studio/runs/`.

| Run | What happened | Status |
| --- | --- | --- |
| Narrator concepts v3 (3 designs × 2+ takes) | [Line-up](assets/narrator-v3-lineup.jpg). Aesthetic labels "good" to "best"; no known character recognised in any image. The owner chose take 1 of the Lantern Keeper, seen as a woman, and named her **Lotus** ([reference](assets/lotus-reference.jpg)) | Measured |
| Gender check | The tagger flagged that several "male" concepts read as female. A `must` list now turns such misses into hard fails and triggers regeneration | Measured |
| Environments | Haunted hallway and night kitchen plates ([hallway](assets/env-hallway.jpg), [kitchen](assets/env-kitchen.jpg)) scored 0.68 (aesthetic "normal"); the kitchen showed one mug, not two (prompt adherence gap the tagger did not catch) | Measured |
| Hybrid composite | The two plates animated in Remotion with camera push-ins, lighting-engine flicker, a knock shake, subtitles and synthesised sound: 12 s, 5.2 MB. Code animated and lit the art; it drew nothing | Measured |
| Identity: CCIP calibration | Distances from Lotus to the other concepts were 0.04–0.17, all under the default 0.178 "same character" threshold, because they share hair colour, eye colour and palette. **CCIP alone cannot tell our designs apart**; it only catches gross drift | Measured |
| Identity: reference conditioning (IP-Adapter Plus, Apache 2.0) | [Lotus in a new scene](assets/lotus-ipadapter-test.jpg): coat, green accents, lantern and rendering style carried over; hair length and face shape drifted, and the reference's background bled into the scene. QA still passed it (0.955), confirming the identity gate is too lenient | Measured |
| Identity: close-up portrait (IP-Adapter, scale 0.6) | [Reference vs portrait](assets/lotus-portrait-test.jpg): hair over one eye, green streak, green eye, coat and lantern all held; this framing kept her face closer than the full-body scene did. The reference's rocky background bled through again. QA 0.923, CCIP 0.064; 194 s | Measured |

**Conclusions.** (1) Open anime models give professional-looking key art and backgrounds at no cost beyond compute. (2) Reference conditioning alone is not enough for a locked identity. Lotus needs a character LoRA trained on a curated sheet (T-041), with stricter identity checks: signature-feature tags (hair over one eye, coat, lantern), a CCIP threshold calibrated on her own images (for example 0.05), and a vision-language comparison against the reference (T-044). (3) CPU generation (3.5–9 minutes per image, depending on the host) proves the pipeline but cannot produce episodes. A GPU (T-039) is the next requirement.

## Sources

Model cards (licence fields and LICENSE files): Hugging Face pages for cagliostrolab/animagine-xl-4.0, OnomaAIResearch/Illustrious-XL-v2.0, Laxhar/noobai-XL-1.1, Qwen/Qwen-Image-Edit-2511, Qwen/Qwen-Image-2512, Qwen/Qwen-Image-2.1, Tongyi-MAI/Z-Image-Turbo, black-forest-labs/FLUX.2-klein-4B, black-forest-labs/FLUX.2-dev, MiniMaxAI/MiniMax-H3, MiniMaxAI/MiniMax-H3-Image, Wan-AI/Wan2.2-I2V-A14B, Wan-AI/Wan2.2-Animate-2-14B, Wan-AI/Wan2.2-S2V-14B, lightx2v/Wan2.2-Lightning, MeiGen-AI/InfiniteTalk, IndexTeam/Index-anisora, Lightricks/LTX-2, GensPI/Vidu-S3, tencent/HunyuanVideo-1.5, deepghs/ccip_onnx. Pricing: [Modal](https://modal.com/pricing). Reported: [anime checkpoint comparison](https://insiderllm.com/guides/best-anime-stylized-checkpoints-local-image-generation/), [open video licences](https://fuser.studio/articles/best-open-source-video-models), [Wan 3.0 status](https://kenerateai.com/blogs/is-wan-3-0-open-source), [GPU prices](https://aliteq.com/runpod-vs-vast-vs-lambda-cheapest-gpu-cloud), [Cloudflare free tier](https://github.com/hayestravis992/free-ai-image-generation-api-comparison), [fal prices](https://preprice.app/ai-costs/fal), [Kaggle quota](https://gpuperhour.com/blog/free-cloud-gpus-and-credits), [CCIP docs](https://deepghs.github.io/imgutils/main/api_doc/metrics/ccip.html).
