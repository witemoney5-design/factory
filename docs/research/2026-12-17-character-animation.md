# Character animation and cinematic production for Lotus and story scenes

- **Date:** 2026-12-17
- **Task:** T-058
- **Agent:** Claude (research only; nothing installed in the project, nothing bought, no account made, nothing committed)
- **Scope:** how to make Lotus (and original story characters) truly animated, not a slideshow, at $0 first.

Labels: **Verified** (primary source read on 2026-12-17; URL given) · **Measured** (run here: 4-core x86 container, 15 GB, no GPU) · **Reported** (a secondary page or a summary of an official page) · **Unverified** (not confirmed; do not rely on it) · **Assumption** (judgment). Nothing here is filled in from memory as Verified.

## 0. Starting point and what changed since earlier reports

- Today Lotus is a **raster character**: SDXL-generated body poses (10 poses, gated by identity checks) with face-only inpainted expressions, composed in Remotion with camera moves, Rhubarb mouth cues and procedural sound ([Lotus report](2026-12-12-lotus-storyteller.md) §4–5). Her mouth, blink and head are not animated; this is the "talking slideshow" the owner wants to leave.
- The code-drawn SVG rig of [2026-12-11-character-system.md](2026-12-11-character-system.md) (walks, points, gazes) is the best CPU animation FACTORY has, but it drives cartoon silhouettes, not Lotus's generated anime design.
- [2026-12-11-image-pipeline.md](2026-12-11-image-pipeline.md) already lists Wan 2.2 (Apache 2.0), Animate, S2V, AniSora, and the revenue-gated LTX/MiniMax licences. **New here:** the Hunyuan territory clause, the CogVideoX registration clause, the exact LTX-2 threshold, talking-head licences, rigging and 3D licences, and a measured CPU WebGL figure.
- **Change to note:** `RESEARCH.md` says "Rhubarb has no official Arm Linux build". Rhubarb's README describes building from source with CMake for "less-common" systems (Verified, below), so an Arm build is plausible but untested (Unverified).

**Owner direction in AGENTS.md (2026-12-17), applied to this report:** the floating-cutout format is rejected; Lotus is the traveling host on screen about 10-20% of a video, and 80-90% is the story's own animated characters and scenes. So the story-character route (section 5 and the Tier 1-3 scene plans in section 6) matters more than Lotus's own rig, and the same puppet or neural method must work for any new original character, not only for Lotus. FACTORY does not upload; the owner publishes manually.

## 1. Lip sync

| Tool | Licence (commercial use) | CPU / Arm / headless | Quality and notes | Status |
| --- | --- | --- | --- | --- |
| **Rhubarb Lip Sync** | MIT; its licence page says lip-sync data produced belongs to the user (Verified: [LICENSE.md](https://raw.githubusercontent.com/DanielSWolf/rhubarb-lip-sync/master/LICENSE.md)) | CLI, TSV/XML/JSON output, `--machineReadable`; Windows/macOS/Linux binaries, build-from-source section in the README (Verified: [README](https://raw.githubusercontent.com/DanielSWolf/rhubarb-lip-sync/master/README.adoc)). Already runs here at about 10 s per 6 s clip ([character report](2026-12-11-character-system.md)). Arm: Unverified | 9 mouth shapes (A–H, X). English recogniser (PocketSphinx) plus a "phonetic" recogniser for other languages (Reported by repo page). Good enough for stylised mouths | I did not confirm a latest release date (Unverified); the project is old and stable rather than active (Assumption) |
| **Kokoro + misaki phonemes** | Kokoro-82M Apache-2.0 (Verified: [HF API](https://huggingface.co/api/models/hexgrad/Kokoro-82M)); misaki Apache-2.0 (Verified: [LICENSE](https://raw.githubusercontent.com/hexgrad/misaki/main/LICENSE)) | misaki's `g2p(text)` returns phonemes and tokens (Verified: [README](https://raw.githubusercontent.com/hexgrad/misaki/main/README.md)); espeak-ng is an optional fallback (a GPL-3 program, called as a separate process). CPU | Phoneme text is exact (no recognition errors). Whether Kokoro exposes per-phoneme durations or timestamps through its pipeline: **Unverified** (not found on the pages read). If it does, phoneme→viseme mapping needs no audio analysis and beats Rhubarb on accuracy; if not, keep Rhubarb or force-align | Kokoro model card last modified 2025-04-10 (Verified, HF API) |
| **Montreal Forced Aligner (MFA)** | Code MIT (Verified: [LICENSE](https://raw.githubusercontent.com/MontrealCorpusTools/Montreal-Forced-Aligner/main/LICENSE)). Pretrained models: MFA's docs say a distributed model gets CC BY 4.0 by default and other MFA models carry it (Reported: [MFA docs](https://montreal-forced-aligner.readthedocs.io/en/latest/user_guide/models/model_versions.html)); the English acoustic model's own licence line: **Unverified** | Conda install; CPU (Kaldi based); heavy install, not a light dependency (Assumption). Arm conda packages: Unverified | Word and phone alignments from text plus audio; high accuracy | Active (Reported) |
| **wav2vec2 phoneme aligners** | `facebook/wav2vec2-lv-60-espeak-cv-ft` Apache-2.0 (Verified: [HF API](https://huggingface.co/api/models/facebook/wav2vec2-lv-60-espeak-cv-ft)). **Blocker:** `facebook/mms-300m` and the popular MMS forced-aligner derivative are **CC-BY-NC-4.0** (Verified: [mms-300m](https://huggingface.co/api/models/facebook/mms-300m), [aligner](https://huggingface.co/api/models/MahmoudAshraf/mms-300m-1130-forced-aligner)); the `ctc-forced-aligner` code is BSD-2 (Verified) but its default model is the NC one | CPU feasible for short clips (Assumption) | Phoneme-level, language-flexible | Use only the Apache wav2vec2 phoneme model |
| **Allosaurus** | Repo is **GPL-3.0** (Verified: [LICENSE](https://raw.githubusercontent.com/xinjli/allosaurus/master/LICENSE)); model-weight licence Unverified | `pip install allosaurus`, CPU/GPU (Verified: README) | Universal phone recogniser; noisy output | Avoid: no advantage over Rhubarb/misaki, GPL friction |
| **Papagayo-NG** | Not verified (repo licence file not retrievable, Unverified) | GUI tool, manual phoneme editing (Assumption) | Not suited to an automated pipeline | Skip |

**Verdict:** keep Rhubarb now; test whether Kokoro/misaki can give timed phonemes (cheap to check) and map them to visemes. Neither needs a GPU.

## 2. 2D rigging

| Option | Licence / cost | Automation and headless | Fit for Lotus |
| --- | --- | --- | --- |
| **Live2D Cubism** | Editor FREE or PRO usable commercially if the most recent annual sales are under 10 million yen; at or above, PRO (paid) is required (Reported from Live2D's own help pages: [other_06](https://help.live2d.com/en/other/other_06/), [license_25](https://help.live2d.com/en/license/license_25/)). Publishing content built on the **Cubism SDK** needs a release-licence contract, with an exemption for small-scale enterprises and general users under 10 million (sales currency not stated on the page fetched); the exemption does **not** cover "Expandable Applications such as avatar systems" (Verified: [help sdk_001](https://help.live2d.com/en/sdk/sdk_001/), [SDK licence](https://www.live2d.com/en/sdk/license/)). A separate agreement applies to VTuber streaming above 20 million yen (Verified: SDK licence page). Whether rendering a Live2D model to a video file (no SDK shipped) needs the release licence: **Unverified** (pages are silent; ask Live2D) | Editor is a GUI application; no headless authoring found. The Cubism Core runtime is proprietary (Reported: SDK page lists "Proprietary and Open Software License Agreements"). Linux/Arm support: Unverified | Industry standard for expressive 2D (blink, brows, breathing, hair physics, head turn via parameters). But Lotus's layered parts must be cut and painted by hand, then rigged in the GUI: an owner or artist task, hours to days. Core is closed source, so rendering inside Remotion depends on Live2D's web SDK terms (Unverified) |
| **Inochi2D / Inochi Creator / Inox2D** | Inochi2D framework and Inochi Creator are BSD-2-Clause (Verified: [inochi2d](https://raw.githubusercontent.com/Inochi2D/inochi2d/main/LICENSE), [creator](https://raw.githubusercontent.com/Inochi2D/inochi-creator/main/LICENSE)). **Inox2D** (Rust renderer) is BSD-2-Clause, with OpenGL and **WASM/WebGL** renderers (Verified: [README](https://raw.githubusercontent.com/Inochi2D/inox2d/main/README.md)). The itch.io build of Creator is sold at $30–40 while source builds are free (Reported: itch.io page) | Creator is a GUI editor (Linux/Windows/macOS per Reported listings). Inox2D's WebGL renderer can run in headless Chrome (SwiftShader WebGL2 works here: Measured, §3). Physics (hair, clothing) and parameter bindings are part of the format (Reported) | The only open, commercial-safe, Live2D-like route. Cost: same manual art-splitting and rigging work as Live2D; Inox2D maturity and coverage of all node types: **Unverified** (renders "all models we could test"; README claim). Maintenance: Unverified |
| **Spine** | Paid: Professional $379 on sale ($449 list), Enterprise ($2,499 + $379 a user) for businesses at or above $500,000 revenue; **runtimes require each user to hold a Spine Editor licence** (Verified: [purchase](https://esotericsoftware.com/spine-purchase), [runtime licence](https://raw.githubusercontent.com/EsotericSoftware/spine-runtimes/4.2/LICENSE), [editor licence](https://esotericsoftware.com/spine-editor-license), updated 2026-12-11) | Editor is GUI; trial cannot save/export | Great for skeletal animation, but not $0 and weaker for faces than Live2D. Not recommended at $0 |
| **DragonBones** | Runtime MIT (Verified: [DragonBonesJS](https://raw.githubusercontent.com/DragonBones/DragonBonesJS/master/LICENSE)); editor status and licence: Unverified | Editor GUI | Legacy; not recommended (Assumption) |
| **Rive** | Runtimes MIT (Verified: [rive-wasm](https://raw.githubusercontent.com/rive-app/rive-wasm/master/LICENSE)). Editor free to create but exports carry a Rive splash screen on the free plan; commercial needs a paid plan (Reported: [Rive docs](https://rive.app/docs/account-admin/pricing)); price disagrees across pages | Editor is a web app (account needed) | Needs an account and a paid plan; built for UI, not character faces. Skip |
| **Blender Grease Pencil** | Blender is GPL (Verified: [COPYING](https://raw.githubusercontent.com/blender/blender/main/COPYING)); output ownership statement not read (Unverified) | Headless Python possible; see §3 | Draws 2D in 3D space; good for hand-drawn effects, not for rigging a generated painting |
| **Moho Pro 14** | $399.99 one-time (Reported: Moho's store via search summary) | Command-line render exists; current flags Unverified | Not $0 |
| **Mesh-deformation rig in WebGL (pixi.js / three.js) inside Remotion** | pixi.js MIT (Verified: [LICENSE](https://raw.githubusercontent.com/pixijs/pixijs/dev/LICENSE)); three.js MIT (Verified: npm package.json, v0.187.0, installed here) | Fully code-driven; Remotion renders it in headless Chromium; WebGL2 works with software rendering here (**Measured**, §3) | The only route that needs no GUI, no account and no fee, and that an agent can author and test. Cost: parts must exist as separate transparent layers (hair front/back, eyes, brows, mouth set, head, torso, arms, coat, lantern), and the deformation maths (head turn, breathing, hair sway, blink) is written once in code |

**Key difficulty for every 2D route (Assumption):** Lotus's art is one flattened generated image. A rig needs clean layers, including hidden areas behind hair, eyelids and mouths. Generating layer-separated art (layer-by-layer prompts, segmentation, then inpainting of occluded parts) is plausible with tools FACTORY already runs, but I found and verified no turnkey open model for it. This is the main risk of the 2D route and needs a prototype.

## 3. 3D: VRM, Blender, motion data

### VRM route

| Item | Finding |
| --- | --- |
| **three-vrm** | MIT, pixiv (Verified: [LICENSE](https://raw.githubusercontent.com/pixiv/three-vrm/dev/LICENSE)); npm `@pixiv/three-vrm` **3.6.1** installed here with three 0.187.0 (Measured). Its README (page read) mentions v3, VRMLoaderPlugin and WebGPU-renderer MToon materials but, on the page the tool returned, did not list expressions, spring bones or look-at; the feature set (expressions, spring bones, lookAt, VRMA animation) is **Unverified** by me |
| **VRoid Studio** | pixiv's help pages state that models made with Studio can be used commercially, including selling model data, and that bundled base models and preset parts remain pixiv content with their own terms; building an app that generates models from Studio meshes needs a separate licence (Reported: [help article](https://vroid.pixiv.help/hc/en-us/articles/4405813333657-Can-I-use-the-models-created-with-VRoid-Studio-Stable-Ver-for-commercial-purposes), [guidelines](https://vroid.com/en/studio/guidelines); summary of the pages, not the terms text). Studio is a GUI app (Windows/macOS per Reported listings); no automation found. The official terms page 404ed; read it before use |
| **Headless rendering** | Headless Chrome 158 gave **WebGL 2.0 through SwiftShader** (Measured). A test scene (75,280 triangles, toon material, shadow map 2048², MSAA, 1080×1920) rendered at **about 62–67 ms a frame** on 4 cores (Measured, 2 runs; no skinning, no outline pass, no MToon). That is about 2 s of CPU per second of 30 fps video for the 3D layer alone, so a 45 s episode adds roughly 1.5 minutes. A real VRM (skinning, spring bones, MToon outlines) will cost more, and the 2-OCPU Arm VM will be slower (both Assumption; test with a real VRM) |
| **Quality** | Honest ceiling: a VRoid-style 3D anime doll. It reads as "VTuber / mobile game", not as the 2D painted Lotus. Her canon (face, covered eye, hair, coat, lantern) must be rebuilt by hand in VRoid Studio or Blender, so the identity gates (trained on the 2D design) would not apply as they do now (Assumption) |

### Blender headless

- Blender 4.0 and later require OpenGL 4.3 (Reported, [developer PR](https://projects.blender.org/blender/blender/pulls/112575)); EEVEE uses it. Whether EEVEE or Workbench render in background mode on a machine with no GPU through Mesa software rendering: **Unverified** (no Blender here, not tested). Cycles runs on CPU without a GPU (general knowledge; not verified here). Speed of Cycles CPU for a 1080×1920 toon scene: Unverified; expect minutes a frame at useful sample counts (Assumption), i.e. hours for a 1-minute video. Blender is not the CPU route; Three.js in Chromium is.
- Blender is also the sensible tool to retarget and bake motion offline, once, on the owner's side or in CI.

### Motion data

| Source | Terms | Notes |
| --- | --- | --- |
| **Mixamo** | Adobe's FAQ (as summarised by search) allows royalty-free personal, commercial and non-profit use of characters and animations; raw assets may not be redistributed or sold standalone; not for Enterprise/Federated Adobe IDs or China; using it to train ML models is excluded (Reported: [Mixamo FAQ](https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html), page returned 403 to the fetch tool so the wording is Unverified) | Needs an **Adobe ID** (an account: owner decision). Web download only, no official API found (Unverified) |
| **CMU Mocap Database** | "The motion capture data may be copied, modified, or redistributed without permission" (Verified: [CMU FAQ](https://mocap.cs.cmu.edu/faqs.php)); the FAQ does not mention commercial use specifically | Formats ASF/AMC and C3D, not BVH; third-party BVH conversions exist (Verified: FAQ says so). Skeleton is a real-person mocap rig that must be retargeted onto a VRM (Assumption: work) |
| **Own motion** | Procedural or hand-keyed clips (VRMA / bone curves in code) | No licence risk; walks, sits and gestures can be authored in code as the existing SVG rig does |

### Image-to-3D (turn the 2D Lotus into a mesh)

| Model | Licence | Note |
| --- | --- | --- |
| **CharacterGen** | Apache-2.0 repo and HF model (Verified: [LICENSE](https://raw.githubusercontent.com/zjp-shadow/CharacterGen/main/LICENSE), [HF API](https://huggingface.co/api/models/zjpshadow/CharacterGen)) | Single image to a posed 3D anime character (title, README); needs a GPU (Assumption: diffusion-based); output quality for a specific design: Unverified |
| **UniRig** (auto-rigging) | MIT (Verified: [HF API](https://huggingface.co/api/models/VAST-AI/UniRig)) | Skeleton and skinning for meshes; GPU, Unverified |
| **InstantMesh** | Apache-2.0 (Verified: [HF API](https://huggingface.co/api/models/TencentARC/InstantMesh)) | Image to mesh, not anime-specific |
| **Hunyuan3D-2 / 2.1** | Tencent Hunyuan Community licence; the same family's video licence excludes the EU, UK and South Korea (Verified for HunyuanVideo-1.5 and for Hunyuan3D-2's LICENSE: [Hunyuan3D-2](https://raw.githubusercontent.com/Tencent-Hunyuan/Hunyuan3D-2/main/LICENSE)) | **Blocker** for a worldwide audience (see §5) |
| **Stable Fast 3D** | Stability AI community licence, gated (Verified: [HF API](https://huggingface.co/api/models/stabilityai/stable-fast-3d)); thresholds not read | Needs an HF account (gated) |

Honest limit: image-to-3D of a stylised anime girl usually gives a rough mesh needing manual clean-up and rigging (Assumption). A hand-built VRM is more reliable than these.

## 4. Neural talking heads

| Model | Licence finding | Hardware | Commercial and CPU verdict |
| --- | --- | --- | --- |
| **Talking Head Anime 3 (THA3)** | Code MIT; **models CC BY 4.0, commercial use allowed with attribution** (Verified: [README](https://raw.githubusercontent.com/pkhungurn/talking-head-anime-3-demo/main/README.md)) | README: "require a recent and powerful Nvidia GPU" (Verified) | Takes **one 512×512 front-facing anime image** and gives pose and expression controls (blink, brows, mouth, head and body rotation); built for exactly this. Commercial-OK. GPU needed; CPU speed Unverified (PyTorch could run on CPU slowly, Assumption). Input must be a clean front portrait with transparent background; Lotus's covered eye and hair are risks (Assumption). Dated project (2022) |
| **Talking Head Anime 4 (THA4)** | Models and images **CC BY-NC 4.0** (Verified: [README](https://raw.githubusercontent.com/pkhungurn/talking-head-anime-4-demo/main/README.md)) | Nvidia GPU | **Blocker**: non-commercial |
| **LivePortrait** | Code MIT; **InsightFace models are non-commercial research only**; the licence file says to remove and replace InsightFace detection models for commercial use (Verified: [LICENSE](https://raw.githubusercontent.com/KwaiVGI/LivePortrait/main/LICENSE)). A community ComfyUI node uses MediaPipe instead (Reported: README) | Nvidia GPU (Linux/Windows); Apple Silicon "maybe 20x slower than RTX 4090" (Verified: README) | Conditional: only after replacing the face detector. Trained on human faces; anime results Unverified. Not CPU viable |
| **SadTalker** | Apache-2.0 with listed third-party exceptions (Verified: [LICENSE](https://raw.githubusercontent.com/OpenTalker/SadTalker/main/LICENSE); exceptions list not read). The README says the non-commercial restriction was removed (Verified: README). HF metadata says MIT (inconsistent) | GPU preferred; CPU mode exists (Reported) | Photoreal faces, stiff results (Assumption). Not suited to anime |
| **MuseTalk** | Code MIT; "the trained model are available for any purpose, even commercially"; HDTF dataset permission is the owner's problem; other models used must follow their own licences (whisper, DWPose, S3FD…) (Verified: [README](https://raw.githubusercontent.com/TMElyralab/MuseTalk/main/README.md)) | 30+ fps on a Tesla V100; a 4 GB RTX 3050 Ti laptop made an 8 s video in about 5 minutes in fp16 (Verified: README) | Lip-sync inpainting on a mouth region of real video; anime fit Unverified. GPU only |
| **EchoMimic v3** | Apache-2.0, "we claim no rights over your generated contents" (Verified: [README](https://raw.githubusercontent.com/antgroup/echomimic_v3/main/README.md)) | 12 GB VRAM via a community UI, 16 GB via ComfyUI (Verified: README, community claims) | Commercial-OK on the face of it; built on Wan 2.1; anime fit Unverified. GPU only |
| **Hallo / Hallo3** | MIT (Verified: [HF API](https://huggingface.co/api/models/fudan-generative-ai/hallo)) but the README lists **InsightFace** face-analysis models as a dependency (Verified) | Tested on A100 | Same InsightFace problem as LivePortrait; Unverified whether it can be swapped |
| **Wav2Lip** | **Non-commercial**: "any form of commercial use is strictly prohibited" (Verified: [README](https://raw.githubusercontent.com/Rudrabha/Wav2Lip/master/README.md)); a paid commercial version exists | GPU | **Blocker** |
| **Wan2.2-S2V-14B / Animate-14B / InfiniteTalk** | Apache-2.0 (Verified: [S2V](https://huggingface.co/api/models/Wan-AI/Wan2.2-S2V-14B), [Animate](https://huggingface.co/api/models/Wan-AI/Wan2.2-Animate-14B)) | 14B models; the standard commands need about 80 GB, less with offload (Verified: [Wan2.2 README](https://raw.githubusercontent.com/Wan-Video/Wan2.2/main/README.md)) | Commercial-OK and the best neural option for a **speaking close-up**; GPU credit only |

**Verdict:** none of the neural heads runs usably on CPU (Assumption; no CPU speed was found for any). Commercial-safe candidates: THA3, MuseTalk, EchoMimic v3, Wan S2V/Animate. All need a GPU; none is verified on Lotus's art. Never ship Wav2Lip or THA4; treat LivePortrait and Hallo as blocked until the InsightFace dependency is removed.

## 5. Story-scene animation

### Image-to-video models

| Model | Licence | Minimum GPU | Speed (Reported unless stated) | Anime suitability |
| --- | --- | --- | --- | --- |
| **Wan2.2 I2V-A14B** | Apache-2.0 (Verified: [HF API](https://huggingface.co/api/models/Wan-AI/Wan2.2-I2V-A14B)); "no rights claimed over generated content" (Verified: model card) | 80 GB for the plain command, less with `--offload_model` and fp8 (Verified: README) | LightX2V benchmark on an RTX 5090: 4-step distilled 720p image-to-video about 26.7 s against about 2,685 s for the 40-step model (Reported, search summary of the lightx2v pages; clip length not stated, assume 5 s). That is about 11 s of video per GPU-minute distilled vs about 0.1 s undistilled (Assumption from the unstated length) | Generic; works from an anime keyframe, character drift and flicker are the usual failures (Assumption) |
| **Wan2.2 TI2V-5B** | Apache-2.0 (Verified: HF API) | **24 GB (RTX 4090)** for 720p at 24 fps (Verified: README) | About 9 minutes for a 5 s 720p clip on an RTX 4090 (Reported, several pages) ≈ 0.55 s of video per GPU-minute undistilled | Same; the cheapest Wan to run |
| **Wan2.2-Lightning** (4-step LoRAs) | Apache-2.0 (Verified: [HF API](https://huggingface.co/api/models/lightx2v/Wan2.2-Lightning)) | As the base model | Claims "x20 speed-up" (Reported) | Quality loss on fine motion (Assumption) |
| **Index-AniSora** | Apache-2.0 (Verified: [HF API](https://huggingface.co/api/models/IndexTeam/Index-anisora)) | 24 GB+ (image report, Reported) | Not found | **Anime-specialised**, the best stylistic match; checkpoint last updated 2025-10-31 |
| **LTX-Video / LTX-2.x** | Repo code Apache-2.0, but **model weights** are under the LTX-2 community licence (Verified: [LTX-2 README](https://raw.githubusercontent.com/Lightricks/LTX-2/main/README.md)); entities with annual revenue of at least $10,000,000 must take a separate commercial licence (Verified: [LICENSE-2](https://raw.githubusercontent.com/Lightricks/LTX-2/main/LICENSE-2)) | FP8 and offload flags for small GPUs (Verified: README); numbers not stated | Fast; not measured here | Free for FACTORY while under $10M (Assumption on its revenue); a revenue cap that FACTORY accepts for now |
| **CogVideoX** | 2B: Apache-2.0 (Verified: [HF API](https://huggingface.co/api/models/zai-org/CogVideoX-2b)). **5B / 5B-I2V / 1.5: "CogVideoX LICENSE": commercial use requires registering and obtaining a free basic licence at open.bigmodel.cn; over 1 million visits a month needs another licence** (Verified: [LICENSE](https://huggingface.co/zai-org/CogVideoX-5b-I2V/raw/main/LICENSE)) | 5B diffusers from about 5 GB with offload and INT8; 6 s clips at 8 fps; A100 about 90 s (2B) / 180 s (5B), H100 about half (Verified: [model card](https://huggingface.co/zai-org/CogVideoX-5b-I2V/raw/main/README.md)) | 6 s at 8 fps is low frame rate; 720×480 | Older and weaker; the registration step is an account (owner decision) |
| **HunyuanVideo / 1.5** | Tencent Hunyuan Community licence: **does not apply in the EU, UK and South Korea, and use or display of the output outside the Territory is unlicensed** (Verified: [LICENSE](https://raw.githubusercontent.com/Tencent-Hunyuan/HunyuanVideo-1.5/master/LICENSE) lines 3, 17, 35) | Large | n/a | **Blocker**: a YouTube/TikTok audience includes the excluded regions |

Seconds of video per GPU-minute are **Reported or Assumption**; the owner should treat them as ranges until a pilot on Modal measures them.

**Cost sketch (Assumption):** Modal Starter gives about $30 a month; an L4 costs about $0.74 an hour ([image report](2026-12-11-image-pipeline.md), Verified there), about 40 L4-hours. An L4 is slower than a 4090, so undistilled TI2V-5B might give roughly 0.2–0.5 s of video per GPU-minute, around 8–20 minutes of finished clips a month at best. With 4-step distillation, several times more. The free credit supports a few hero shots per episode, not full-length video generated shot by shot.

### CPU-only alternatives (layered 2.5D)

- **Depth:** `Depth-Anything-V2-Small` is Apache-2.0, but **Base and Large are CC-BY-NC-4.0** (Verified: [Small](https://huggingface.co/api/models/depth-anything/Depth-Anything-V2-Small-hf), [Base](https://huggingface.co/api/models/depth-anything/Depth-Anything-V2-Base-hf)). Intel DPT models are Apache-2.0 (Verified: [dpt-large](https://huggingface.co/api/models/Intel/dpt-large)). Marigold depth is OpenRAIL++ (Verified: [HF API](https://huggingface.co/api/models/prs-eth/marigold-depth-v1-1)). Any of these runs on CPU for a single image (Assumption). Prefer a hand-painted depth or layer split for key shots.
- **Method:** split each generated plate into 3–5 depth layers, inpaint the hidden areas behind the foreground (the image pipeline already has inpainting), then move the layers with a three.js or pixi camera in Remotion, adding particles, fog, rain, light flicker, lantern glow. Characters on top are puppet-rigged (§2) or 3D (§3). Remotion CPU render of such scenes was measured at about 1.2–1.5 s per video second ([storytelling report](2026-12-11-storytelling-engine.md)).
- **Limits (Assumption):** gives the "motion comic / parallax" look; can show camera moves, drifting light, small idle motion and one rigged character. It cannot make arbitrary new motion (turning around, running into frame, hands doing a task), cannot show a second character acting naturally, and shows stretched edges when the camera moves too far. Story beats that need real action need GPU shots or must be staged with silhouettes, cutaways, shadows and sound (a standard horror technique).

## 6. Recommendation

### What Lotus should be

**A 2D layered puppet of her existing design, driven by code (WebGL meshes in Remotion), with an Inochi2D/Inox2D-compatible rig as the later upgrade; not a new 3D body.**

Reasons: it keeps the approved 2D identity and the existing identity gates; it needs no account or fee; it renders on CPU; it can express exactly the list the owner gave (lip sync, blink, brows, gaze, head turn, breathing, hair sway, simple gestures). 3D VRM is viable technically (three-vrm MIT, SwiftShader works) but means re-modelling Lotus by hand, and its look differs from her painted self. Neural heads are GPU-only and are one-shot add-ons, not the base.

### Tier 1: $0, CPU only (Oracle Arm 2 OCPU or this machine)

- **Lotus:** layered 2D puppet in pixi.js or three.js: separate layers (hair front/back, eyes, brows, 6–9 mouth shapes from Rhubarb or misaki, eyelids, head, torso, arm, coat, lantern), mesh warps for breathing and head turn, spring-like hair and coat sway, procedural blink and gaze, gesture keyframes written in code, shadows as a blurred ellipse and foot contact in code. Honest quality: **"good VTuber-style puppet"**, a clear step above a slideshow; no true 3/4 turns; no walking cycle except a stylised glide; no interaction with objects beyond a few scripted poses.
- **Story scenes:** 2.5D layered plates with particles and lighting, silhouettes, shadows, the existing Remotion camera and sound design. Honest quality: motion-comic, can hold attention in horror/mystery (implied action) and weaker in action or comedy.
- **Main risks:** getting clean layers from a flat generated image (unproven; a first prototype decides it); effort of the first rig; Arm performance of SwiftShader (untested). Rig and layers are the real cost, not licences.

### Tier 2: free GPU credit (Modal about $30 a month)

- Everything in Tier 1, plus **a few GPU shots per episode**: Wan2.2 TI2V-5B or I2V with Lightning for 3–5 s hero shots, Index-AniSora for anime-leaning shots, Wan2.2-S2V or EchoMimic v3 for one speaking close-up per episode, THA3 to generate extra expression frames from the portrait. All Apache/MIT/CC BY.
- Honest quality: strong two or three hero moments per episode (character moves, hair, a turn), then puppet and parallax between. Each GPU shot needs identity and flicker QA; expect 30–60% rejection (Assumption).
- Risks: credit exhausted after about 10–20 minutes of generated video at best; drift of Lotus's face (gates exist); owner signup and card terms for Modal are unchecked.

### Tier 3: small paid GPU (about $0.30–0.50 an hour for a 4090, Reported earlier; set a hard monthly cap)

- Same pipeline with more GPU shots per episode (a full action sequence or a talking Lotus for entire scenes), LoRA-trained identity, Animate-14B to copy performance clips onto Lotus. Wan 14B quality needs 48–80 GB cards, which cost more (Assumption).
- Honest quality: near "real anime short" for 3–5 s shots, still not consistent minute-long acting; hands, props and multi-character shots still fail often.
- Risks: cost creep, per-shot QA time, Wan's 5 s limit forcing cuts.

### What not to do

Do not use Wav2Lip, THA4, MMS-based aligners (CC-BY-NC), HunyuanVideo or Hunyuan3D (territory clause), Depth-Anything Base/Large (NC). Do not buy Spine or Moho for a $0 studio. Do not use LivePortrait or Hallo until the InsightFace models are replaced.

## 7. Licence blockers found

1. Wav2Lip: non-commercial. 2. THA4: CC BY-NC. 3. LivePortrait and Hallo: InsightFace models are non-commercial. 4. MMS (mms-300m) aligners: CC-BY-NC. 5. HunyuanVideo and Hunyuan3D: licence void in the EU, UK and South Korea and for output used there. 6. Depth-Anything-V2 Base/Large: CC-BY-NC. 7. Spine: paid, per user, runtime needs an Editor licence. 8. Live2D: free only under 10 million yen of annual sales and the release licence excludes "Expandable Applications"; use of rendered video unconfirmed. 9. LTX-2.x: free only below $10M revenue. 10. CogVideoX-5B: needs registration.

## 8. Decisions for the owner

1. **Rig approach:** approve a prototype of the code-driven 2D puppet for Lotus (needs layered art; costs effort, not money). Alternative: commission or hand-cut layers and a Live2D/Inochi rig (a manual job).
2. **VRoid / Mixamo / Rive / Modal / CogVideoX registration** each need an account; decide which, if any, to open.
3. **Live2D:** if Live2D is wanted, ask Live2D in writing whether videos rendered from a Cubism model need the SDK release licence.
4. **Modal GPU:** whether to proceed with T-039 and the $30 credit; set a cap for any paid GPU.
5. **Audience regions:** confirms that Hunyuan models stay excluded.

## 9. Suggested next prototypes (small, testable)

1. Split one Lotus pose into layers and animate blink, mouth, breathing and head sway in pixi inside Remotion; measure render time here and on the Arm VM.
2. Test whether Kokoro/misaki yields per-phoneme timings.
3. Build a real VRM and measure three-vrm in SwiftShader (the 65 ms figure above is a synthetic scene).
4. One Modal pilot: Wan2.2 TI2V-5B and Lightning on a Lotus keyframe; record seconds of video per GPU-minute and identity-gate pass rate.

## Sources

Licence files and model cards are linked inline (all fetched 2026-12-17). Search-derived (Reported) items: Live2D help pages, VRoid help pages, Mixamo FAQ, Rive docs, Moho pricing, Blender OpenGL PR, Wan speed figures (LightX2V pages). Measurements: headless Google Chrome for Testing 158 with `--use-angle=swiftshader`, three 0.187.0, 75,280-triangle toon scene, 1080×1920, 2 runs of 20 frames (62–67 ms a frame), 4-core x86 container.
