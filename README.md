# System Setup

This repository contains Ansible playbooks and configurations to automate the setup of my development environments on both macOS and Linux.

## Quick Start

The setup process is primarily driven by `make` commands which wrap Ansible playbooks.

1.  **Bootstrap:** Run the appropriate bootstrap script for your OS. This installs essential dependencies like Ansible.
    *   **Ubuntu:** `./bootstrap/ubuntu.sh`
    *   **macOS:** `./bootstrap/darwin.sh`

2.  **Updates:** Quickly refresh coding agents.
    ```bash
    make updates
    ```

3.  **Terminal:** Configure the terminal environment (fish, tmux, vim, git, kitty).
    ```bash
    make term
    ```

4.  **Full Setup:** Fully converge the local machine based on its hostname.
    ```bash
    make setup
    ```
    This applies shared tools, 1Password CLI, and machine-specific roles.

## Makefile Commands

*   `make updates`: Refreshes coding agents through `updates.yml`. This requires privilege escalation and may prompt for a password.
*   `make nas`: Runs the `nas.yml` playbook to mount the NAS (macOS uses the current user with sudo privileges).
*   `make term`: Runs the `terminal.yml` playbook to configure the terminal environment.
*   `make setup`: Runs `setup.yml` to fully converge the local machine using its exact hostname, including Holly's complete Sunshine/Sway host service.
*   `make -C utils/hal_low_power apply`: Temporarily minimizes HAL's CPU and GPU power use until its next reboot without changing Wi-Fi.
*   `make backup`: Locks Holly against game launches, verifies the persistent NAS automount, backs up `~/wip`, Sunshine pairing state, and an immutable snapshot of local game state. A successful run records the completion time used by the backup status utility.
*   `make backup-status`: Shows the last successfully completed backup date recorded for each host on the NAS.

## Ansible Structure

The configuration is managed by Ansible playbooks and roles.

### Playbooks

*   `updates.yml`: Refreshes coding agents.
*   `terminal.yml`: Configures the terminal environment using the `terminal` role.
*   `setup.yml`: Applies shared foundational tools through `core-tools`, installs the 1Password CLI, then applies roles selected by the machine's exact hostname. The hostname-to-role mapping is defined in `machines.yml`.

### Roles

*   `core-tools`: Installs common command-line tools and system-wide shell environment support. On macOS, installs or upgrades the latest `openclaw/tap/gogcli` release through Homebrew, providing `gog` on `PATH` for Philby's Google Workspace tools. Google account authorization stays with the calling user and is not part of machine setup.
*   `nas-mount`: Mounts the network-attached storage.
*   `sway-desktop`: Sets up the Sway tiling window manager and related tools for a graphical Linux environment.
*   `sunshine-host`: Fully configures Holly's native Sunshine package, input and seat permissions, headless Sway session, session-managed game launchers, application list, persistent state directory, and boot-time systemd services. Versioned game runtimes live under `/opt/games`, mutable state remains local, and validated content is externally managed on Iceburg.
*   `openmw`: Builds and selects the pinned OpenMW 0.52.0 RC1 runtime on Rocks and Holly. This release candidate adds clustered lighting, higher precision post-processing normals, and water rendering fixes. Rocks receives local launcher/content-editor integration and Holly keeps its separate Sunshine-managed game profile.
*   `comfyui`: Installs Holly's pinned native ROCm/ComfyUI environment and persistent image-generation service. Model downloads to `/opt/models` are managed through `utils/comfyui` and called by Ansible. See [the ComfyUI utility guide](utils/comfyui/README.md) for model updates, SSH access, API workflows and benchmarks.
*   `holly-btop`: Installs Ubuntu's GPU-enabled btop together with the ROCm SMI runtime and development symlink it needs to detect Holly's Radeon RX 7900 XTX. Keeping both btop and ROCm SMI package-managed avoids source and distro builds replacing each other during updates. Creates an unprivileged `btop` SSH account using a copy of `system`'s authorized public keys, refreshed by `make setup`. Connect with `ssh -t btop@holly` to enter btop directly; quitting ends the SSH session. The account requires public-key authentication, forces all SSH commands into btop, and disables forwarding and SSH user startup scripts. It provides no administrative process-control privileges, remote shell, or file-transfer access.
*   `godot`: Installs the Godot Engine editor binary from https://godotengine.org/download (no extra runtime dependencies; bring your own editor/IDE).
*   `terminal`: Configures fish, tmux, vim, git, and other terminal applications.

### Configuration

*   `machines.yml`: Defines which roles to apply to each exact hostname.
*   `group_vars/all/theme.yml`: Contains a centralized color scheme used across various applications like kitty and Waybar.

## Sunshine Host Operations on Holly

The terminal role manages SSH and Git configuration through `make setup`.
On Rocks, HAL, and system, connections to `holly` or `holly.smeg` forward the
local 1Password SSH agent explicitly, even if `SSH_AUTH_SOCK` points to another
agent. On Holly, GitHub HTTPS remotes use SSH for pushes and keep HTTPS for
fetches. Connect with `ssh system@holly.smeg`, then push normally; authorize
key use in 1Password on the originating desktop. Forwarding lasts for that SSH
connection. An explicit repository `remote.*.pushurl` overrides Git's
`pushInsteadOf` rule and must itself use SSH.

Verify from the originating desktop with:

```bash
make -C utils/verify_1password_ssh verify-holly
```

The Sunshine role is applied only through `make setup`. Runtime operations and
the committed Moonlight cover-art source are self-contained under
`utils/sunshine_host`:

```bash
make -C utils/sunshine_host status
make -C utils/sunshine_host verify
make -C utils/sunshine_host pairings
make -C utils/sunshine_host api-check
make -C utils/sunshine_host pin PIN=1234
```

Live pairing state remains private under `/var/lib/sunshine-host`; setup creates
that directory but never imports or overwrites its pairing files. Setup creates
and applies a private web-manager credential there once, and the Sunshine host
utility consumes it so PIN pairing needs no operator-managed password.
The Sunshine service permits thread priorities down to nice -15, matching its
streaming thread requests, which previously produced `setpriority` permission
errors on Holly.
Controller button preflight for controller-driven launchers is controlled by
`sunshine_host_controller_preflight_enabled` and is disabled by default. When
enabled, it waits for a readable Sunshine virtual input device before starting
the game.

## Holly Game Runtime Operations

`make setup` builds the pinned OpenMW runtime, installs state directories and
configuration, and deploys Moonlight launch contracts. It never imports a game
or compiles Quake III or ROCKNIX. Bring those runtimes up one at a time:

```bash
make -C utils/game_runtimes status-quake3
make -C utils/game_runtimes build-quake3
make -C utils/game_runtimes verify-quake3

make -C utils/game_runtimes status-rocknix
make -C utils/game_runtimes build-rocknix
make -C utils/game_runtimes verify-rocknix
```

Holly's Moonlight `morrowind` entry uses pinned
[OpenMW 0.52.0 RC1](https://gitlab.com/OpenMW/openmw/-/tags/openmw-52-rc1)
with [MOMW Post Processing Pack 1.18](https://modding-openmw.gitlab.io/momw-post-processing-pack/).
The graphics profile enables clustered per-pixel lighting, ambient occlusion,
volumetric clouds and mist, sun shafts, bloom, HDR tone mapping and underwater
effects. It retains 8x MSAA, 16x anisotropic filtering, distant terrain,
4K shadow maps and reflective water at 1080p/60. Depth of field is disabled.

Stop Morrowind before applying setup; the updated profile takes effect on the
next Moonlight launch. Setup manages the graphics settings and shader load
order, while the publisher's `shaders.yaml` parameters are seeded only when
absent or empty so subsequent F2 adjustments survive setup. The original
Morrowind.ini supplies engine and weather settings required by 0.52, without
changing the curated plugin order. Holly uses a 32-cell preload cache and
three preload workers after its November 9/10 logs exhausted the default
20-cell cache. Controls, saves and the
existing game content remain in their current locations. Shader assets are
checksum-pinned under `/opt/games/openmw-shaders`; the launcher fails if an
enabled shader is missing.

Quake3e and ROCKNIX are installed as immutable versioned trees under
`/opt/games`. ROCKNIX runs its pinned AMD64 rootfs through Docker and mounts the
existing ROM library directly from `/mnt/iceburg/roms`. Quake III
PK3 content is externally managed at `/mnt/iceburg/roms/ports/quake3/baseq3`;
setup validates but never copies or modifies ROM content. Eaadwig is deferred
and documented only in `eadwig.md`.

## OpenMW Authoring on Rocks

Rocks uses the same pinned OpenMW source revision and `/opt/games/openmw/current`
layout as Holly, but has no Sunshine service or Sunshine game state. `make setup`
installs the runtime, launcher, content editor, desktop entries, authoring tools,
and the same Iceburg Morrowind content order used by Holly. Local editor projects,
controls, settings, and saves remain under the system user's normal OpenMW paths.

```bash
make -C utils/game_runtimes status-openmw
make -C utils/game_runtimes verify-openmw
```

## Quest Client Operations on HAL

Quest USB, ADB, and Moonlight APK operations are isolated from the Sunshine
host utility:

```bash
make -C utils/quest_client check
make -C utils/quest_client install-pane
make -C utils/quest_client wireless-pair IP_PORT=192.168.1.x:pair-port
make -C utils/quest_client install-wireless IP_PORT=192.168.1.x:adb-port
make -C utils/quest_client mtp-enable
```

The Quest utility consumes the APK root from the Ansible-managed
`/etc/setup-system/hal-locations.mk` file rather than defining another
workspace path.


## Eaadwig world promotion

The world repository's `make deploy DEPLOY_SHA256=<approved-sha256>` uploads
the tested package into `/opt/games/eaadwig/`, verifies its archive and file
checksums, installs `<sha256>/` and atomically selects `current`. Deployment
and game launches share the existing Sunshine game-session lock.

The Sunshine role creates the deployment-user-writable destination and adds
the `eaadwig` application. Its wrapper reuses the packaged launcher's content
order and arrival logic, starts in Scriptorium, and keeps the world's disabled
audio. Saves/configuration live under `/var/lib/sunshine-host/games/eaadwig`;
logs/cache live under `/var/cache/sunshine-host/games/eaadwig`. Mutable settings
are seeded only when absent. Neither setup nor deployment imports legacy saves.

Apply through `make setup` on Holly. Verify an installed release with
`make -C utils/sunshine_host eaadwig-verify` and inspect its session with
`make -C utils/sunshine_host eaadwig-log`.
