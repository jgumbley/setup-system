"""Prepare and inspect the native ComfyUI environment, invoked only through make."""
import argparse
import ast
from collections import Counter
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile
from types import SimpleNamespace


MESH_CONDITION = 'if cell_key in all_keys and ni_key in all_keys and nj_key in all_keys and diag_key in all_keys:'
MESH_CORRECTION = 'if active_signs[idx, (1 << i) + (1 << j)] != active_signs[idx, 7] and cell_key in all_keys and ni_key in all_keys and nj_key in all_keys and diag_key in all_keys:'


def mesh_source(source, restore=False):
    tree = ast.parse(source)
    node, = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'voxel_to_mesh_surfnet']
    function = ast.get_source_segment(source, node)
    old, new = (MESH_CORRECTION, MESH_CONDITION) if restore else (MESH_CONDITION, MESH_CORRECTION)
    if function.count(new) == 1 and old not in function:
        return source
    if function.count(old) != 1 or new in function:
        raise RuntimeError('Surface-net source does not match the managed correction')
    updated = source.replace(function, function.replace(old, new), 1)
    ast.parse(updated)
    return updated


def mesh_patch(root, restore=False):
    path = root / 'app/comfy_extras/nodes_hunyuan3d.py'
    if restore and not path.exists():
        print('changed=false')
        return
    source = path.read_text()
    updated = mesh_source(source, restore)
    if updated != source:
        path.write_text(updated)
    print('changed=' + str(updated != source).lower())


def mesh_check(root):
    import torch

    torch.set_num_threads(2)
    path = root / 'app/comfy_extras/nodes_hunyuan3d.py'
    source = path.read_text()
    if mesh_source(source) != source:
        raise RuntimeError('Installed surface-net correction is missing')

    class Progress:
        def __init__(self, total):
            pass

        def update(self, count):
            pass

    def extract(text, volume):
        node, = [n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == 'voxel_to_mesh_surfnet']
        namespace = {'torch': torch, 'comfy': SimpleNamespace(utils=SimpleNamespace(ProgressBar=Progress))}
        exec(compile(ast.get_source_segment(text, node), str(path), 'exec'), namespace)
        vertices, faces = namespace['voxel_to_mesh_surfnet'](volume, threshold=0.6, device=torch.device('cpu'))
        counts = Counter()
        for a, b, c in faces.tolist():
            counts.update((tuple(sorted((a, b))), tuple(sorted((b, c))), tuple(sorted((c, a)))))
        return vertices, faces, {'vertices': len(vertices), 'triangles': len(faces), 'boundary_edges': sum(n == 1 for n in counts.values()), 'nonmanifold_edges': sum(n > 2 for n in counts.values())}

    axis = torch.linspace(-1, 1, 32)
    z, y, x = torch.meshgrid(axis, axis, axis, indexing='ij')
    cases = {
        'sphere': 0.6 + 0.7 - torch.sqrt(x*x+y*y+z*z),
        'ellipsoid': 0.6 + 1 - torch.sqrt((x/0.65)**2+(y/0.45)**2+(z/0.8)**2),
        'torus': 0.6 + 0.18 - torch.sqrt((torch.sqrt(x*x+y*y)-0.55)**2+z*z),
        'thin_box': 0.6 + torch.minimum(torch.minimum(0.6-torch.abs(x), 0.6-torch.abs(y)), 0.02-torch.abs(z-1/31)),
    }
    report = []
    for name, field in cases.items():
        bv, bf, before = extract(mesh_source(source, restore=True), field)
        av, af, after = extract(source, field)
        assert torch.equal(bv, av), name
        assert after['boundary_edges'] == after['nonmanifold_edges'] == 0, (name, after)
        if name == 'thin_box':
            assert before['nonmanifold_edges'] == 1581 and after['triangles'] == 1440, (before, after)
        else:
            assert torch.equal(bf, af), name
        report.append({'case': name, 'original': before, 'corrected': after})
    print(json.dumps({'device': 'cpu', 'cases': report}, indent=2))


def mesh_preflight(root):
    workspace = Path(__file__).resolve().parent / '.runtime'
    workspace.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='mesh-preflight-', dir=workspace) as directory:
        staged = Path(directory)
        path = staged / 'app/comfy_extras/nodes_hunyuan3d.py'
        path.parent.mkdir(parents=True)
        path.write_bytes((root / 'app/comfy_extras/nodes_hunyuan3d.py').read_bytes())
        mesh_patch(staged)
        mesh_check(staged)


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def prepare(role, root, uv):
    pins = json.loads((role / "files/runtime.json").read_text())
    root.mkdir(parents=True, exist_ok=True)
    run(uv, "python", "install", pins["python"])
    if not (root / "venv/bin/python").exists():
        run(uv, "venv", "--python", pins["python"], str(root / "venv"))
    run(uv, "pip", "sync", "--python", str(root / "venv/bin/python"),
        "--require-hashes", "--index-strategy", "unsafe-best-match",
        str(role / "files/requirements.lock"))
    run(str(root / "venv/bin/python"), "-B", "-m", "rocm_sdk", "init")
    app = root / "app"
    if not app.exists():
        run("git", "clone", "--branch", pins["comfyui_tag"], "--depth", "1", pins["comfyui_repo"], str(app))
    actual = subprocess.check_output(["git", "-C", str(app), "rev-parse", "HEAD"], text=True).strip()
    if actual != pins["comfyui_commit"]:
        raise RuntimeError(f"ComfyUI revision mismatch: {actual}")
    mesh_patch(root)
    run(uv, "pip", "check", "--python", str(root / "venv/bin/python"))


def versions(root):
    import torch
    data = {
        "python": platform.python_version(), "kernel": platform.release(),
        "os": platform.freedesktop_os_release()["PRETTY_NAME"],
        "loaded_amdgpu_srcversion": Path("/sys/module/amdgpu/srcversion").read_text().strip(),
        "installed_amdgpu_srcversion": subprocess.check_output(
            ["modinfo", "-F", "srcversion", "amdgpu"], text=True).strip(),
        "driver_packages": subprocess.check_output(
            ["dpkg-query", "-W", "amdgpu-dkms", "amdgpu-dkms-firmware"], text=True).strip(),
        "torch": torch.__version__, "hip": torch.version.hip,
        "gpu_available": torch.cuda.is_available(),
        "comfyui_commit": subprocess.check_output(
            ["git", "-c", f"safe.directory={root / 'app'}", "-C", str(root / "app"), "rev-parse", "HEAD"],
            text=True).strip(),
        "packages": dict(sorted((d.metadata["Name"], d.version) for d in importlib.metadata.distributions())),
    }
    if torch.cuda.is_available():
        data["gpu"] = torch.cuda.get_device_name(0)
        data["vram_bytes"] = torch.cuda.get_device_properties(0).total_memory
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "versions", "mesh-patch", "mesh-restore", "mesh-check", "mesh-preflight"])
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--role", type=Path)
    parser.add_argument("--uv")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.role, args.root, args.uv)
    elif args.action == 'versions':
        versions(args.root)
    elif args.action == 'mesh-check':
        mesh_check(args.root)
    elif args.action == 'mesh-preflight':
        mesh_preflight(args.root)
    else:
        mesh_patch(args.root, restore=args.action == 'mesh-restore')
