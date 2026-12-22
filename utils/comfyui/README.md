# Holly's native ComfyUI

The `comfyui` Ansible role in `setup-system` owns Holly's native Python runtime,
AMDGPU driver, configuration and systemd service. Apply it through `make setup`.
For development, `make test_role role=comfyui` uses the same exact-host role
selection. The helper `make -C utils/comfyui setup-pane` opens that operation in
the `comfyui-setup` tmux session, with the `comfyui` tag to skip unrelated roles.

Before a new setup, `make holly-session-inspect` reports the old remote setup
panes and their child processes. `make holly-session-close` closes that session
only when all panes are dead or idle shells with no children. Then
`make holly-view-close` closes the local idle `holly-setup` window. These targets
retain the ComfyUI service, models, outputs and setup files and refuse to kill
an active installation.

## Hunyuan UV and PBR textures

### Surface-net extraction correction

The pinned ComfyUI surface-net extractor connects four active cells without
checking whether their shared grid edge crosses the isosurface. This creates
extra faces on thin structures. `runtime.py` applies a guarded, idempotent
correction to face eligibility. It preserves vertex positions and refuses
unrecognised source. A full role run restores only this managed correction
before the upstream checkout, then reapplies it; other source edits remain
protected by the checkout's `force: false` policy.

Use `make holly-paint-review` and `make holly-paint-patch` for the existing
reviewed workspace deployment, then `make holly-mesh-preflight` to test a
temporary workspace copy of the actual installed source. Apply through
`make holly-mesh-setup`: the exact-host role with tag `comfyui-mesh` checks the
queue is idle, applies and validates the patch, and restarts ComfyUI through
its normal handler. Enter sudo credentials only in the setup pane. Verify
with `make holly-mesh-check`.

The CPU regression checks preserve sphere, ellipsoid and torus vertices and
faces exactly. A thin box changes from 1,581 non-manifold edges to zero, with
the same 722 vertices. This fixes extra face creation; it does not solve all
surface-net ambiguous-cell configurations or establish facial likeness.
Validate the resulting character geometry before painting it. Keep the same
reference and generation settings when measuring this correction.

The `comfyui-paint` role tag installs the pinned Hunyuan3D 2.1 node pack,
Xatlas UV unwrapping, mesh cleanup/decimation, the HIP-built rasterizer and
native mesh inpainting extension. Only this custom-node folder is whitelisted.
It retains the installed Torch/ROCm versions by constraining the additional
hash-locked dependencies against `requirements.lock`.

`paint-sources.json` pins the upstream integration. `paint-models.json` pins
22 paint/DINO files (11.4 GB) by immutable revision, size and SHA-256. Downloads
reuse the existing resumable, verified model downloader under
`/opt/models/hunyuan-paint`; runtime inference uses these local paths.
The installation adapts upstream output/temp paths to ComfyUI's configured
state directories and retains CPU offloading for Holly's 24 GB GPU.

From this directory:

```sh
make holly-paint-inspect
make paint-lock
make holly-paint-review
make holly-paint-patch
make holly-paint-setup
make holly-paint-validate
```

Review the patch before applying it. Setup uses the exact-host Ansible runner
and `pane.sh`; type sudo credentials only in the setup pane. It downloads
weights first, requires an idle queue, stops ComfyUI for extension installation,
validates real UV generation and AMD triangle rasterization, then restarts with
the node whitelist. A failed installation remains visibly failed; do not submit
new work until it has been repaired. `make paint-validate` is a module smoke
check; a completed, visually inspected textured export is still required to
validate generation quality. Existing shape generation continues to use the
native checkpoint already installed.

`make paint-source` creates the initial source inspection checkout and manifest;
`make paint-metadata` creates the initial weight manifest. Both refuse to replace
an existing manifest. Model files and runtime build artifacts are not committed.

`make paint-generate MESH=/var/lib/comfyui/output/example.glb IMAGE=/path/reference.png OUTPUT=/path/new-run`
uses the standard ComfyUI API to reduce the mesh to 50,000 faces, unwrap UVs,
generate six views at 512 pixels, bake 2048-pixel albedo and metallic/roughness
maps and export GLB. The output directory must be new; submission identifiers,
API/UI workflows and results are retained. The validator requires UV coordinates
and both PBR texture references in the GLB. Use `make holly-paint-progress` to
inspect downloads and native build activity without starting another job.
`make holly-paint-generate` accepts the same three paths on Holly.
`make holly-paint-collect OUTPUT=/absolute/remote/run` collects that run into a
new `.runtime/<run-name>` directory on the controlling host.

## Models

From this directory:

```sh
make
make verify
```

Ansible creates `/opt/models` with the correct ownership, then calls the same
`make models` target as the service user. `models.json` is the single source for
the destination paths, immutable Hugging Face revision URLs, file sizes and
SHA-256 hashes. All six files are public downloads; no Hugging Face token is
required. Downloads resume into `.part` files and become visible to ComfyUI only
after size and hash verification. A lock prevents concurrent download/clean
operations. Existing files are verified on every invocation, including Ansible
reruns; incorrect files cause an explicit failure.

Files managed by this utility:

```text
/opt/models/
  checkpoints/hunyuan_3d_v2.1.safetensors
  diffusion_models/ernie-image.safetensors
  diffusion_models/z_image_bf16.safetensors
  text_encoders/ministral-3-3b.safetensors
  text_encoders/qwen_3_4b.safetensors
  vae/ae.safetensors
  vae/flux2-vae.safetensors
```

`vae/ae.safetensors` and `diffusion_models/z_image_bf16.safetensors` come from
`Comfy-Org/Z-Image`, the ComfyUI-ready repackaging of Tongyi-MAI's Z-Image
(`text-to-image`, Apache-2.0, ungated). Upstream `Tongyi-MAI/Z-Image` itself
ships only diffusers-format weights, which ComfyUI does not load directly, so
the Comfy-Org split files are what this manifest installs. The upstream text
encoder `qwen_3_4b.safetensors` was already present and matches the pinned
Comfy-Org revision hash, so only the diffusion model and VAE are new downloads.
Both are pinned to revision `94d47a468ec820d29a5dc09d4642539d76d49542`.

### Z-Image

Z-Image is a `text-to-image` model (Apache-2.0, ungated) repackaged by Comfy-Org
as single-file weights. Load it with `UNETLoader` (`z_image_bf16.safetensors`),
`CLIPLoader` with type `qwen_image` (`qwen_3_4b.safetensors`) and `VAELoader`
(`ae.safetensors`). The published `z-image-api.json` workflow is the reference
graph and runs at CFG 1.0 with the euler/simple sampler; eight steps already
produce a usable image. Use `EmptySD3LatentImage` for the latent. No LoRA and no
reference images are part of this workflow.

The role also creates `/opt/models/loras` and registers `loras: loras/` in
`/etc/comfyui/extra_model_paths.yaml`. ComfyUI discovers supported LoRA files
recursively there. Locally trained adapters are published separately from the
pinned downloads, so `make clean` does not remove them. The sibling
`lora-char` repository's `make publish-comfyui` publishes its completed adapter
and verifies discovery through the ComfyUI API.

The role's `comfyui-model-paths` tag applies just platform/manifest checks,
model/state directories, search paths and service activation. It uses the
existing hostname-checked `test_role` runner and leaves runtime, package and
driver provisioning out of a LoRA publication.

To replace the model artifacts, update their URLs, sizes and SHA-256 hashes in
`models.json`, then run:

```sh
make clean
make
```

`clean` deletes only the explicitly listed weights and their
partial downloads, leaving unrelated models, uploads and generated output
untouched. During setup, the checksum-verified previous VAE is preserved as
`vae/flux2-vae-klein.safetensors`; the previous Klein diffusion model and text
encoder are also left in place for switching back.
Deleted weights can be downloaded again. Stop generation before replacing
weights; reapply the role afterwards to publish the new inventory and restart
the service. If a filename changes, clean with the old manifest before editing
it, and update the workflow loader filename as well.

The ERNIE-Image files are pinned to an immutable revision of
`Comfy-Org/ERNIE-Image` and verified by size and SHA-256 before installation.

### Hunyuan3D 2.1 shape generation

The Comfy-Org checkpoint combines the single-image shape pipeline into one
7,365,943,290-byte safetensors file. It is pinned to revision
`d28dcff0eb85a3740955e24cb1d53def66591278`; the manifest records its SHA-256.
The role registers `/opt/models/checkpoints` with ComfyUI. The native Hunyuan3D
workflow produces an untextured GLB for Blender sculpting; this does not install
the separate paint model or supply character rigging.

On Holly, `make setup-models-pane` applies just model directories, verified
downloads, search paths, inventory and service activation using the normal
hostname-checked role runner. Run with an idle generation queue. The pane may
request the become password. This path leaves the ROCm runtime and driver alone.
Do not run `make clean` when adding this model: existing image weights are kept
and verified. `make model-metadata` inspects upstream metadata for future updates.
From another checkout, `make holly-diff` prepares a patch against Holly's actual
model-management sources; review it before `make holly-patch`. Neither commits.

After setup, `make hunyuan-check` requires an idle queue and runs a synthetic
sphere image through the native checkpoint, image encoder, 30 diffusion steps,
128-resolution mesh decoding and GLB export. It validates nonempty mesh data and
saves the API/UI graphs, submission ID, history, GLB, timing and sampled VRAM
under a new `.runtime/hunyuan-<timestamp>/` directory. `make holly-hunyuan-check`
runs this on Holly. This is a runtime check, not a character-likeness assessment.

Sources: [checkpoint](https://huggingface.co/Comfy-Org/Hunyuan-3D-2.1),
[native ComfyUI workflow](https://docs.comfy.org/tutorials/3d/hunyuan3D-2).

## Runtime and driver

`../../roles/comfyui/files/runtime.json` records the selected versions.
`requirements.in` pins the upstream ComfyUI requirements by commit and selects
AMD's `gfx1100` PyTorch wheels. `requirements.lock` fixes every transitive Python
dependency and its accepted artifact hashes. After changing runtime versions,
regenerate it using `make lock`, validate with `make prepare` and
`make gpu-check`, then apply the role. Keep the Python/Torch fields in
`runtime.json` synchronized with `requirements.in`.

The initial selection is ComfyUI v0.34.0, Python 3.12.13, ROCm 7.14.1,
PyTorch 2.11.0, torchvision 0.26.0 and torchaudio 2.11.0. The runtime is under
`/opt/comfyui`; mutable state is under `/var/lib/comfyui` and caches under
`/var/cache/comfyui`.

The same lock includes `rocm[devel]==7.14.1`. Setup and `make prepare` initialize
its development tree under the environment's `site-packages/_rocm_sdk_devel`,
providing the HIP compiler, headers and HIP/hipBLAS/rocBLAS CMake packages for
external builds such as the Philby models pane's llama.cpp. Setup owns this SDK;
consuming workspaces own their source, builds and runtime configuration. Keep
the SDK in place while those binaries depend on its libraries.

`rocm-sdk init` and `rocm-sdk path` can expand files and update package records;
run initialization through setup, not from a consuming workspace. Read-only
inspection can locate the initialized `_rocm_sdk_devel` package and check its
files directly. No separate global ROCm APT repository is used for this SDK.

AMD's available Ubuntu Resolute driver repository is pinned to 31.40.1 with its
matching firmware. On 2026-09-05 the newer documented 31.50.0 repository URL
returned HTTP 404. Installing the DKMS driver prepares the next boot; the role
does not reboot or unload Holly's active display driver. After reboot, verify
the loaded module and rerun the benchmark before calling that driver validated.

Sources:

- [ROCm 7.14.1 compatibility matrix](https://rocm.docs.amd.com/en/docs-7.14.1/compatibility/compatibility-matrix.html)
- [AMD native PyTorch installation](https://rocm.docs.amd.com/projects/ai-ecosystem/en/latest/frameworks/pytorch/install.html)
- [AMD 31.40.1 Ubuntu driver installation](https://instinct.docs.amd.com/projects/amdgpu-docs/en/docs-31.40.1/install/detailed-install/package-manager/package-manager-ubuntu.html)
- [Native Klein workflows](https://docs.comfy.org/tutorials/flux/flux-2-klein)

## Connection

On Holly, use `http://127.0.0.1:8188`. For a remote client, open an SSH tunnel:

```sh
ssh -N -L 8188:127.0.0.1:8188 system@holly.smeg
```

Then use `http://127.0.0.1:8188` on that client as well. Authentication is the
existing SSH key authentication to Holly. The listener is loopback-only.
WebSockets use `ws://127.0.0.1:8188/ws?clientId=<your-uuid>` through the same
tunnel. The standard `/upload/image`, `/prompt`, `/history`, `/view`, `/queue`,
`/object_info`, `/models/*` and `/ws` routes are provided directly by ComfyUI.
`--disable-api-nodes` disables external paid-provider nodes; it does not disable
these local automation routes.

In Blender's ComfyUI add-on preferences, set Server Address to that HTTP URL.
No provider API key or custom authentication headers are required. Import one
of the API workflows below. These use core nodes only. Generated PNGs contain
the submitted `prompt` graph; the included client also supplies the editable
UI `workflow` metadata and checks both when retrieving each PNG.

## Workflows and automation

The ERNIE-Image native API graph is in `workflows/text-to-image-api.json`. The
previous Klein reference-editing graph is retained for switching back.

The managed ERNIE graph loads `antigone/antigone-ernie-step500.safetensors`
through node 14 (`LoraLoaderModelOnly`) at strength 1.0 by default. Both its
scheduler and guider use that adapted model. Include `antigone` in the prompt
to request the character; change node 14's `strength_model` to adjust the
effect (0 disables it). The adapter must first be published from `lora-char`.
Existing custom workflows are unaffected; clients holding an older copy of
the managed graph need to reload `/etc/comfyui/text-to-image-api.json`.

Their inputs are:

| Parameter | Node input |
| --- | --- |
| Prompt | `4.inputs.text` |
| Seed | `6.inputs.noise_seed` |
| ERNIE LoRA strength | `14.inputs.strength_model` |
| ERNIE output width/height | `5.inputs.width/height` |
| Klein edit output width/height | `5.inputs.width/height` and `8.inputs.width/height` |
| Reference image | `14.inputs.image` in the editing graph |

Use dimensions divisible by 16. Upload a reference with `/upload/image`, then
put its returned filename (including any subfolder) in node 14. Reference
conditioning preserves the image's aspect ratio and limits it to roughly one
megapixel; output dimensions are independently exposed. The ERNIE-Image
workflow uses the standard BF16 8B model, batch size one, Euler sampling, the
simple scheduler, 50 steps, CFG 4, denoise 1, a fixed seed of 42, and 1376 x 768
landscape output. ComfyUI's automatic memory management remains enabled.

Post `{"prompt": <API graph>, "client_id": "<uuid>"}` to `/prompt`; listen on
`/ws`, obtain the output descriptors from `/history/<prompt_id>`, and download
them through `/view`. The helper client implements the complete sequence:

```sh
/opt/comfyui/venv/bin/python client.py generate --workflow text-to-image \
  --prompt 'A cinematic landscape scene at golden hour' --seed 42 \
  --width 1376 --height 768 --output .runtime/example

/opt/comfyui/venv/bin/python client.py generate --workflow reference-edit \
  --image reference.png --prompt 'Change the stone to red sandstone' \
  --seed 43 --width 1024 --height 1024 --output .runtime/edit
```

The initial workflows produce texture source images. Seamless tiling and
physically calibrated normal/roughness maps are not guaranteed by these graphs.

## Verification and performance

```sh
make test
make status
make versions
make installed-gpu-check
make benchmark
```

`installed-gpu-check` exercises the installed `/opt/comfyui/venv` directly,
including integer token transfers, BF16 matrix multiplication, attention and
convolution. `gpu-check` uses the separate workspace runtime from `make prepare`.
The setup pane carries its Ansible tag selection in the launched command so it
survives the tmux environment boundary.

For an agent-run benchmark, `make benchmark-pane` uses the existing
`comfyui-setup` tmux session; `make benchmark-status` reads its progress.
`make inspect` reports the loaded and installed driver, resources and listener.

The benchmark runs the two workflows three times each with different seeds,
uploads a generated material as the edit reference, checks PNG dimensions and
metadata, and writes outputs, histories, API/UI workflows, and `benchmark.json`
under `.runtime/results/<timestamp>/`. It checks for an idle queue before each
request. Time is measured from submission through the WebSocket completion
event, including model loading and image saving. VRAM is sampled every 20 ms
from amdgpu's whole-device counter; the report includes the baseline, sampled
peak, and increase above baseline. It is not a per-process PyTorch allocation
peak, and includes Holly's desktop or any other GPU workload.

Each invocation chooses a new seed from the current Unix time, so reruns do not
reuse fully cached outputs. Set `BENCHMARK_SEED=<integer>` to reproduce a run;
repeating the same seed on a warm server can reuse cached outputs. PNG validation
allows ComfyUI's added `is_changed` image fingerprint while checking the rest of
the submitted graph and the complete editable workflow metadata.

Use an idle GPU for comparable performance results. The first text-to-image
run is cold only when the service has just started. Reference editing follows
text-to-image and therefore starts with some runtime/model state already warm.
`make prepare` and `make dev-server` are developer checks using ignored
workspace state; the latter listens on port 8189 and is not the persistent
service.

### Validation on 2026-09-05

The enabled persistent service passed six generations at 1024 × 1024, batch one,
four steps, using the full BF16 Klein weights and normal memory management.
All three model SHA-256 checks and all five utility tests passed. Upload, prompt,
history, image retrieval and WebSocket completion were exercised successfully;
all six returned PNGs passed dimensions and API/UI workflow metadata checks.

| Workflow | First run in complete benchmark | Warm median | Highest sampled whole-GPU VRAM |
| --- | --- | --- | --- |
| Text-to-image | 3.359 s | 2.218 s | 23.714 GiB |
| Reference editing | 5.692 s | 4.439 s | 23.621 GiB |

This complete benchmark started with a warm service. The preceding first
text-to-image request after service startup took 5.891 s and peaked at
23.791 GiB. That earlier benchmark stopped at an overly strict metadata check
on reference editing; the client was corrected before the complete run above.
These are sampled whole-device readings, not a minimum VRAM requirement.

Local artifacts:

- [Complete benchmark](.runtime/results/20260905T142048Z/benchmark.json)
- [Generated limestone](.runtime/results/20260905T142048Z/text-to-image-first-0.png)
- [Reference-guided stone edit](.runtime/results/20260905T142048Z/reference-edit-first-0.png)
- [Exact installed versions](.runtime/installed-versions.json)

The images are usable material studies, but include borders and are not seamless
textures. The edit broadly preserves the block layout with some changed joints.

The host has Ubuntu 26.04, kernel `7.0.0-29-generic`, 61 GiB system RAM and
3.3 TiB available disk. The loaded AMDGPU source version is
`3C579E7F273939F4A3F71D3`; the installed DKMS source version is
`88983A47E73AF492726AD7C`. **The new driver still requires a reboot and another
benchmark.** These measurements validate the currently loaded driver only.

`make holly-paint-pipeline-check MESH=... IMAGE=... OUTPUT=...` checks the full
paint/export pipeline in a fresh process using a patched workspace copy of the
installed sources. It requires an idle ComfyUI queue and unloads cached models.
It does not alter or restart the service. This validates compatibility changes
before applying them through the role. The bundled model loader code is pinned
and checksum-verified with the model manifest; its loading is explicitly allowed
with local files only.

`make holly-paint-vae-check IMAGE=... OUTPUT=...` compares a full-precision VAE round trip on CPU, MIOpen GPU and native GPU convolution, recording numerical differences and reconstructions in a new output directory.

### Verified compatibility fixes (2026-11-12)

The VAE runs in FP32 with Diffusers `AttnProcessor` (explicit matrix products).
On Holly, the default GPU attention path produced colour artefacts and differed
from a CPU VAE reference by mean absolute pixel error 0.01412; explicit attention
reduced that error to 0.000000243. This is selected deliberately, with no runtime
fallback. The UNet remains FP16 and uses model CPU offloading. The VAE consumes
inputs on the execution device, and slicing/tiling use the VAE's current API.
The full model frame uses orthographic scale 1.3 to include the head and shoes.

The isolated `paint-character-check-07` run completed in 51.3 seconds, with
13.56 GiB sampled whole-device peak VRAM. Front/back albedo and material maps
were visually inspected and the earlier coloured corruption was absent.
The result is a textured, approximately 50,000-triangle mesh with UVs and embedded
albedo/metallic-roughness maps. Rigging and animation topology remain separate
work. Service API export was verified on 13 November after anchoring the
remaining `mr_combined.png` temporary write beside the writable output.
The c0091 and c0168 API runs exported validated, visually reviewed textured GLBs.

## Controlled texture resolution

`holly-paint-generate` and `paint-generate` accept `VIEW_SIZE=512|768`
(default 512). This changes the six generated views while retaining the saved
2048px bake, seed, sampling settings and geometry. Compare the same MESH and
IMAGE using fresh OUTPUT directories. Each graph, timing, sampled whole-GPU
peak and validated GLB is recorded. Do not infer shape-stage memory from a
texture-stage measurement. Keep FP32 VAE explicit attention and CPU offloading.

On 13 November, the same c0168 mesh/reference took 49.42 seconds at 512px
(11.90 GiB sampled whole-GPU peak) and 101.26 seconds at 768px (17.45 GiB).
Geometry was identical, both PBR maps and UVs passed validation, and four
768px renders were inspected. The visual gain was modest; 512 remains the
routine preview default. Use 768 selectively for a detail pass. These are
individual measurements, not guaranteed timings or memory limits.

The 768px evidence is in
`.runtime/antigone-c0168-paint768-20261113b/`; the controlling Philby checkout
has the Blender review at `frames/antigone/work/c0168-paint768-review/` and
the full recommendation in `frames/eadwig/HOLLY3D-COMPARISON.md`.
The request checks resolution and queue availability before creating its run
directory. A busy queue fails explicitly without submitting or reserving an
empty output directory. Existing outputs are still never overwritten.
