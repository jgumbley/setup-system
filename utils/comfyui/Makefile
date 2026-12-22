.DEFAULT_GOAL := models
SHELL := /bin/bash
.SHELLFLAGS := -eu -o pipefail -c
UTILITY := $(abspath .)
ROLE := $(abspath ../../roles/comfyui)
UV := $(shell command -v uv)
BENCHMARK_SEED ?= $(shell date +%s)
SETUP_TAGS ?= comfyui
VIEW_SIZE ?= 512
MODEL_FILES := roles/comfyui/tasks/main.yml utils/comfyui/models.json utils/comfyui/models.py utils/comfyui/client.py utils/comfyui/tests/test_models.py utils/comfyui/Makefile utils/comfyui/README.md
export UV_CACHE_DIR := $(UTILITY)/.runtime/uv-cache
export UV_PYTHON_INSTALL_DIR := $(UTILITY)/.runtime/python
export PYTHONDONTWRITEBYTECODE := 1
export XDG_CACHE_HOME := $(UTILITY)/.runtime/cache
export HF_HOME := $(UTILITY)/.runtime/cache/huggingface
export TORCH_HOME := $(UTILITY)/.runtime/cache/torch

.PHONY: models clean verify help lock prepare gpu-check installed-gpu-check test setup-pane status benchmark benchmark-pane benchmark-status inspect versions dev-server
.PHONY: holly-session-inspect holly-session-close holly-view-close
.PHONY: paint-source paint-metadata paint-lock paint-install paint-validate holly-paint-inspect
paint-source:
	@python3 -B paint.py source

paint-metadata:
	@python3 -B paint.py metadata

paint-lock:
	$(UV) pip compile $(ROLE)/files/paint-requirements.in --python-version 3.12 --index-strategy unsafe-best-match --generate-hashes --emit-index-url --output-file $(ROLE)/files/paint-requirements.lock --quiet

paint-install:
	/opt/comfyui/venv/bin/python -B paint.py install --uv $(UV)

paint-validate:
	/opt/comfyui/venv/bin/python -B paint.py validate

holly-paint-inspect:
	@ssh -T -o BatchMode=yes -o ConnectTimeout=15 holly 'cd ~/wip/setup-system/utils/comfyui && python3 -B - inspect' < paint.py

.PHONY: paint-check paint-models holly-paint-review holly-paint-patch holly-paint-setup holly-paint-validate
.PHONY: mesh-patch mesh-restore mesh-check mesh-preflight holly-mesh-check holly-mesh-preflight holly-mesh-setup
mesh-patch mesh-restore:
	@python3 -B runtime.py $@ --root /opt/comfyui

mesh-check mesh-preflight:
	@/opt/comfyui/venv/bin/python -B runtime.py $@ --root /opt/comfyui

holly-mesh-check:
	@ssh -T -o BatchMode=yes -o ConnectTimeout=15 holly 'make -C ~/wip/setup-system/utils/comfyui mesh-check'

holly-mesh-preflight:
	@ssh -T -o BatchMode=yes -o ConnectTimeout=15 holly 'make -C ~/wip/setup-system/utils/comfyui mesh-preflight'

holly-mesh-setup:
	@ssh -T -o BatchMode=yes -o ConnectTimeout=15 holly 'make -C ~/wip/setup-system/utils/comfyui setup-pane SETUP_TAGS=comfyui-mesh'

paint-check:
	@python3 -B -c 'import ast; from pathlib import Path; [ast.parse(Path(p).read_text()) for p in ["paint.py", "setup_session.py"]]'
	@ANSIBLE_LOCAL_TEMP=$(UTILITY)/.runtime/ansible $(MAKE) -C ../.. check

paint-models:
	@python3 -B paint.py download

holly-paint-review:
	@python3 -B paint.py deploy-review

holly-paint-patch:
	@ssh -T -o BatchMode=yes holly 'cd ~/wip/setup-system && git apply --check -' < .runtime/holly-paint.patch
	@ssh -T -o BatchMode=yes holly 'cd ~/wip/setup-system && git apply -' < .runtime/holly-paint.patch

holly-paint-setup:
	@ssh -T -o BatchMode=yes holly 'make -C ~/wip/setup-system/utils/comfyui setup-pane SETUP_TAGS=comfyui-paint'

holly-paint-validate:
	@ssh -T -o BatchMode=yes holly 'make -C ~/wip/setup-system/utils/comfyui paint-validate'

holly-session-inspect:
	@ssh -T -o BatchMode=yes -o ConnectTimeout=15 holly 'cd ~/wip/setup-system/utils/comfyui && python3 -B - inspect' < setup_session.py

holly-session-close:
	@ssh -T -o BatchMode=yes -o ConnectTimeout=15 holly 'cd ~/wip/setup-system/utils/comfyui && python3 -B - close' < setup_session.py

holly-view-close:
	@python3 -B setup_session.py close-view
.PHONY: model-metadata source-status holly-inspect holly-diff holly-patch setup-models-pane holly-setup-models holly-setup-status
model-metadata:
	curl --fail --silent --show-error 'https://huggingface.co/api/models/Comfy-Org/Hunyuan-3D-2.1?blobs=true' | python3 -c 'import json,sys; data=json.load(sys.stdin); item=next(item for item in data["siblings"] if item["rfilename"]=="hunyuan_3d_v2.1.safetensors"); print(json.dumps({"revision":data["sha"],"file":item},indent=2))'

source-status:
	git -C ../.. status --short

holly-inspect:
	ssh -o BatchMode=yes -o ConnectTimeout=15 holly 'cd ~/wip/setup-system && git status --short && sha256sum roles/comfyui/tasks/main.yml utils/comfyui/models.json utils/comfyui/models.py && df -h /opt/models && curl -fsS http://127.0.0.1:8188/queue'

holly-diff:
	@mkdir -p .runtime/holly-baseline
	@for file in $(MODEL_FILES); do \
		mkdir -p ".runtime/holly-baseline/$$(dirname "$$file")"; \
		ssh -o BatchMode=yes -o ConnectTimeout=15 holly "cat ~/wip/setup-system/$$file" > ".runtime/holly-baseline/$$file"; \
	done
	@{ for file in $(MODEL_FILES); do \
		status=0; diff -u --label "a/$$file" --label "b/$$file" ".runtime/holly-baseline/$$file" "../../$$file" || status=$$?; \
		if [ "$$status" -gt 1 ]; then exit "$$status"; fi; \
	done; } > .runtime/holly-models.patch
	@cat .runtime/holly-models.patch

holly-patch:
	ssh -o BatchMode=yes -o ConnectTimeout=15 holly 'cd ~/wip/setup-system && git apply --check -' < .runtime/holly-models.patch
	ssh -o BatchMode=yes -o ConnectTimeout=15 holly 'cd ~/wip/setup-system && git apply -' < .runtime/holly-models.patch

setup-models-pane:
	$(MAKE) setup-pane SETUP_TAGS=comfyui-models

holly-setup-models:
	ssh -o BatchMode=yes -o ConnectTimeout=15 holly 'make -C ~/wip/setup-system/utils/comfyui test setup-models-pane'

holly-setup-status:
	@test -n "$(PANE)"
	ssh -o BatchMode=yes -o ConnectTimeout=15 holly 'make -C ~/wip/setup-system/utils/comfyui setup-status PANE=$(PANE)'

help:
	@echo 'holly-mesh-setup / holly-mesh-check — apply the managed surface-net correction with an idle queue through the sudo pane, then validate CPU topology regressions'
	@echo 'holly-paint-generate MESH=<Holly service-readable GLB> IMAGE=<Holly PNG> OUTPUT=<new Holly run> VIEW_SIZE=512|768 — controlled texture resolution'
	@echo 'paint-metadata / paint-lock / holly-paint-inspect / holly-paint-review / holly-paint-patch / holly-paint-setup / holly-paint-validate — pinned Hunyuan UV and texture installation'
	@echo 'holly-session-inspect / holly-session-close / holly-view-close — inspect and close idle previous setup panes, retaining files and service'
	@printf '%s\n' 'make hunyuan-check / holly-hunyuan-check Generate and validate one untextured GLB from a synthetic image; requires an idle queue' 'make model-progress / holly-model-progress Show checkpoint download size'
	@printf '%s\n' 'make holly-setup-models / holly-setup-status PANE=<id> Launch and inspect model-only setup on Holly'
	@printf '%s\n' 'make holly-diff / holly-patch Prepare, review and apply only model-management source changes on Holly' 'make setup-models-pane Apply model downloads, paths and inventory through the hostname-checked sudo pane'
	@printf '%s\n' 'make model-metadata    Resolve public Hunyuan3D checkpoint revision, size and hash' 'make source-status     Inspect local setup changes' 'make holly-inspect     Inspect Holly deployment changes, model storage and queue'
	@printf '%s\n' 'make installed-gpu-check Test the installed ROCm runtime without restarting services'
	@printf '%s\n' 'make                   Download and verify the pinned models to /opt/models' 'make verify            Verify all model hashes' 'make clean             Remove only manifest-listed models and partial downloads' 'make lock              Resolve and hash-lock the Python dependencies' 'make prepare           Prepare a workspace runtime for native GPU validation' 'make gpu-check         Test native ROCm, BF16, attention and convolution' 'make test              Run utility tests and workflow validation' 'make setup-pane        Apply the Holly role in a sudo-capable tmux pane' 'make status            Show the persistent service' 'make benchmark         Exercise both API workflows and record timing/VRAM' 'make versions          Report installed runtime versions'

# Python owns the file checks so a changed manifest cannot leave an old weight
# silently accepted by make's timestamp checks. Ansible calls this same target.
models:
	python3 -B models.py download --manifest models.json

.PHONY: hunyuan-check holly-hunyuan-check model-progress holly-model-progress
hunyuan-check:
	/opt/comfyui/venv/bin/python -B client.py hunyuan-check --output "$(UTILITY)/.runtime/hunyuan-$$(date -u +%Y%m%dT%H%M%SZ)"

holly-hunyuan-check:
	ssh -o BatchMode=yes -o ConnectTimeout=15 holly 'make -C ~/wip/setup-system/utils/comfyui hunyuan-check'

model-progress:
	@stat --format='%n %s bytes' /opt/models/checkpoints/hunyuan_3d_v2.1.safetensors*

holly-model-progress:
	ssh -o BatchMode=yes -o ConnectTimeout=15 holly 'make -C ~/wip/setup-system/utils/comfyui model-progress'

verify:
	python3 -B models.py verify --manifest models.json

clean:
	python3 -B models.py clean --manifest models.json

lock:
	$(UV) pip compile $(ROLE)/files/requirements.in --python-version 3.12 --index-strategy unsafe-best-match --generate-hashes --emit-index-url --output-file $(ROLE)/files/requirements.lock --quiet

prepare:
	python3 -B runtime.py prepare --role $(ROLE) --root $(UTILITY)/.runtime --uv $(UV)

gpu-check:
	.runtime/venv/bin/python -B gpu_check.py

installed-gpu-check:
	/opt/comfyui/venv/bin/python -B gpu_check.py

dev-server:
	@mkdir -p .runtime/state/user .runtime/state/input .runtime/state/output .runtime/state/temp
	.runtime/venv/bin/python .runtime/app/main.py --listen 127.0.0.1 --port 8189 --base-directory $(UTILITY)/.runtime/state --disable-auto-launch --disable-all-custom-nodes --disable-api-nodes

test:
	@mkdir -p .runtime
	python3 -B -m unittest discover -s tests -v

setup-pane:
	@tmux has-session -t comfyui-setup 2>/dev/null || tmux new-session -d -s comfyui-setup -x 160 -y 48 -c $(abspath ../..)
	@cd ../.. && TMUX="$$(tmux display-message -p -t comfyui-setup '#{socket_path},#{pid},0')" TMUX_PANE="$$(tmux display-message -p -t comfyui-setup '#{pane_id}')" bash pane.sh test-role-comfyui env ANSIBLE_RUN_TAGS=$(SETUP_TAGS) $(MAKE) test_role-apply role=comfyui

status:
	systemctl --no-pager --full status comfyui.service

benchmark:
	/opt/comfyui/venv/bin/python -B client.py benchmark --seed $(BENCHMARK_SEED) --output $(UTILITY)/.runtime/results

benchmark-pane:
	@tmux has-session -t comfyui-setup
	@TMUX="$$(tmux display-message -p -t comfyui-setup '#{socket_path},#{pid},0')" TMUX_PANE="$$(tmux display-message -p -t comfyui-setup '#{pane_id}')" bash ../../pane.sh comfyui-benchmark $(MAKE) benchmark

benchmark-status:
	@tmux list-panes -s -t comfyui-setup -F '#{pane_id} #{pane_title}' | while read -r pane title; do if [ "$$title" = comfyui-benchmark ]; then tmux capture-pane -p -t "$$pane" -S -40; fi; done

inspect:
	uname -r
	cat /sys/module/amdgpu/srcversion
	modinfo -F srcversion amdgpu
	modinfo -F filename amdgpu
	dpkg-query -W amdgpu-dkms amdgpu-dkms-firmware
	dkms status
	free -h
	df -h /opt/models
	ss -ltn '( sport = :8188 )'
	journalctl -u comfyui.service -n 35 --no-pager
	tmux list-panes -s -t comfyui-setup -F '#{pane_id} #{pane_title}'

versions:
	/opt/comfyui/venv/bin/python -B runtime.py versions --root /opt/comfyui

.PHONY: capture-ernie-repro reproduce-ernie setup-status
capture-ernie-repro:
	@mkdir -p .runtime/ernie-repro
	@test ! -e .runtime/ernie-repro/original-history.json && test ! -e .runtime/ernie-repro/original.png || { echo "Original reproduction already captured; refusing to overwrite it" >&2; exit 2; }
	curl -fsS http://127.0.0.1:8188/history/d407cee8-d5ac-4222-b933-ccd189f298a3 -o .runtime/ernie-repro/original-history.json
	curl -fsS 'http://127.0.0.1:8188/view?filename=buildwas-r0060_00001_.png&subfolder=worldbuilding&type=output' -o .runtime/ernie-repro/original.png

reproduce-ernie:
	@test -n "$(CASE)" || { echo "usage: make reproduce-ernie CASE=<diagnostic-case>" >&2; exit 2; }
	/opt/comfyui/venv/bin/python -B client.py reproduce-ernie --history .runtime/ernie-repro/original-history.json --output .runtime/ernie-repro/$(CASE)

setup-status:
	@tmux capture-pane -pt $(PANE) -S -65

.PHONY: holly-paint-progress
holly-paint-progress:
	@ssh -T -o BatchMode=yes -o ConnectTimeout=15 holly 'cd ~/wip/setup-system/utils/comfyui && python3 -B - status' < paint.py

.PHONY: paint-generate
paint-generate: export MESH := $(MESH)
paint-generate: export IMAGE := $(IMAGE)
paint-generate: export OUTPUT := $(OUTPUT)
paint-generate: export VIEW_SIZE := $(VIEW_SIZE)
paint-generate:
	/opt/comfyui/venv/bin/python -B paint.py generate

.PHONY: holly-paint-generate holly-paint-collect
holly-paint-generate holly-paint-collect: export MESH := $(MESH)
holly-paint-generate holly-paint-collect: export IMAGE := $(IMAGE)
holly-paint-generate holly-paint-collect: export OUTPUT := $(OUTPUT)
holly-paint-generate: export VIEW_SIZE := $(VIEW_SIZE)
holly-paint-generate:
	@python3 -B paint.py remote-generate

holly-paint-collect:
	@python3 -B paint.py collect

.PHONY: paint-pipeline-check holly-paint-pipeline-check
paint-pipeline-check holly-paint-pipeline-check: export MESH := $(MESH)
paint-pipeline-check holly-paint-pipeline-check: export IMAGE := $(IMAGE)
paint-pipeline-check holly-paint-pipeline-check: export OUTPUT := $(OUTPUT)
paint-pipeline-check:
	/opt/comfyui/venv/bin/python -B paint.py pipeline-check

holly-paint-pipeline-check:
	@python3 -B paint.py remote-check

.PHONY: paint-vae-check holly-paint-vae-check
paint-vae-check holly-paint-vae-check: export MESH := $(MESH)
paint-vae-check holly-paint-vae-check: export IMAGE := $(IMAGE)
paint-vae-check holly-paint-vae-check: export OUTPUT := $(OUTPUT)
paint-vae-check:
	/opt/comfyui/venv/bin/python -B paint.py vae-check

holly-paint-vae-check:
	@python3 -B paint.py remote-vae
