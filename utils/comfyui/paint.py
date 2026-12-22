import argparse
import difflib
import hashlib
import importlib.util
import inspect as python_inspect
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import urllib.request


ROOT = Path(__file__).resolve().parent
REPOSITORY = 'https://github.com/visualbruno/ComfyUI-Hunyuan3d-2-1.git'
SOURCE = ROOT / '.runtime/paint-source'
APP = Path('/opt/comfyui/app')
PLUGIN = APP / 'custom_nodes/ComfyUI-Hunyuan3d-2-1'
WEIGHTS = Path('/opt/models/hunyuan-paint')
FILES = [
    'roles/comfyui/tasks/main.yml',
    'roles/comfyui/templates/comfyui.service.j2',
    'roles/comfyui/files/paint-requirements.in',
    'roles/comfyui/files/paint-requirements.lock',
    'utils/comfyui/Makefile',
    'utils/comfyui/README.md',
    'utils/comfyui/paint.py',
    'utils/comfyui/runtime.py',
    'utils/comfyui/tests/test_runtime.py',
    'utils/comfyui/setup_session.py',
    'utils/comfyui/paint-sources.json',
    'utils/comfyui/paint-models.json',
    'utils/comfyui/workflows/paint-api.json',
]


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def fetch(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'setup-system'})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def source():
    if SOURCE.exists():
        raise RuntimeError('Source inspection directory already exists')
    commit = json.loads(fetch('https://api.github.com/repos/visualbruno/ComfyUI-Hunyuan3d-2-1/commits/main'))['sha']
    run('git', 'clone', '--filter=blob:none', '--no-checkout', REPOSITORY, str(SOURCE))
    run('git', '-C', str(SOURCE), 'checkout', '--detach', commit)
    with (ROOT / 'paint-sources.json').open('x') as handle:
        json.dump({'repository': REPOSITORY, 'commit': commit}, handle, indent=2)
    print(json.dumps({'source': str(SOURCE), 'commit': commit}))


def metadata():
    result = []
    for repo, folder in [('tencent/Hunyuan3D-2.1', 'paint'), ('facebook/dinov2-giant', 'dino')]:
        data = json.loads(fetch(f'https://huggingface.co/api/models/{repo}?blobs=true'))
        for item in data['siblings']:
            name = item['rfilename']
            if folder == 'paint':
                if not name.startswith('hunyuan3d-paintpbr-v2-1/'):
                    continue
                relative = name.removeprefix('hunyuan3d-paintpbr-v2-1/')
            else:
                if name not in {'config.json', 'preprocessor_config.json', 'model.safetensors'}:
                    continue
                relative = name
            url = f'https://huggingface.co/{repo}/resolve/{data["sha"]}/{name}'
            if 'lfs' in item:
                size, sha = item['lfs']['size'], item['lfs']['sha256']
            else:
                content = fetch(url)
                size, sha = len(content), hashlib.sha256(content).hexdigest()
            result.append({'path': f'{folder}/{relative}', 'url': url, 'size': size, 'sha256': sha})
        print(f'{repo}: {data["sha"]}', flush=True)
    with (ROOT / 'paint-models.json').open('x') as handle:
        json.dump({'root': str(WEIGHTS), 'models': result}, handle, indent=2)
    print(json.dumps({'files': len(result), 'bytes': sum(x['size'] for x in result), 'paths': [x['path'] for x in result]}, indent=2))


def inspect():
    run('df', '-h', '/opt/models')
    run('systemctl', 'show', 'comfyui.service', '-p', 'MainPID', '-p', 'ActiveState')
    queue = json.loads(fetch('http://127.0.0.1:8188/queue'))
    print(json.dumps({k: len(v) for k, v in queue.items()}))
    cli = (APP / 'comfy/cli_args.py').read_text()
    print('\n'.join(line for line in cli.splitlines() if 'custom-nodes' in line))
    run('/opt/comfyui/venv/bin/python', '-B', '-c', 'import torch, importlib.util; from pathlib import Path; p=Path(importlib.util.find_spec("_rocm_sdk_devel").origin).parent; print(torch.__version__, torch.version.hip, p); print("hipcc", (p/"bin/hipcc").exists()); print("GPU", torch.cuda.get_device_name())')


def status():
    files = [{'path': str(p.relative_to(WEIGHTS)), 'bytes': p.stat().st_size} for p in WEIGHTS.rglob('*') if p.is_file()]
    print(json.dumps({'downloaded_bytes': sum(p['bytes'] for p in files), 'files': files}, indent=2))
    run('systemctl', 'show', 'comfyui.service', '-p', 'MainPID', '-p', 'ActiveState')
    processes = run('ps', '-eo', 'pid,etime,pcpu,comm', capture_output=True, text=True).stdout.splitlines()
    print('\n'.join(line for line in processes if line.split()[-1] in {'COMMAND', 'clang++', 'cc1plus', 'ninja', 'uv', 'curl'}))


def replace(path, old, new):
    text = path.read_text()
    if new in text:
        return
    if old not in text:
        raise RuntimeError(f'Pinned source no longer matches patch: {path}')
    path.write_text(text.replace(old, new))


def patch(plugin=PLUGIN):
    replace(plugin / 'hy3dpaint/utils/multiview_utils.py',
            '        model_path = huggingface_hub.snapshot_download(\n            repo_id=config.multiview_pretrained_path,\n            allow_patterns=["hunyuan3d-paintpbr-v2-1/*"],\n        )\n\n        model_path = os.path.join(model_path, "hunyuan3d-paintpbr-v2-1")',
            f'        model_path = "{WEIGHTS}/paint"')
    replace(plugin / 'hy3dpaint/textureGenPipeline.py',
            'self.dino_ckpt_path = "facebook/dinov2-giant"',
            f'self.dino_ckpt_path = "{WEIGHTS}/dino"')
    replace(plugin / 'hy3dpaint/utils/multiview_utils.py',
            'self.pipeline = pipeline.to(self.device)', 'self.pipeline = pipeline')
    replace(plugin / 'hy3dpaint/convert_utils.py', 'temp_glb = "temp.glb"', 'temp_glb = output_path + ".staging.glb"')
    replace(plugin / 'hy3dpaint/convert_utils.py', 'mr_combined_path = "mr_combined.png"', 'mr_combined_path = output_path + ".mr-combined.png"')
    replace(plugin / 'nodes.py', 'os.path.join(comfy_path, "temp")', 'folder_paths.get_temp_directory()')
    replace(plugin / 'nodes.py', 'os.path.join(comfy_path, "output",', 'os.path.join(folder_paths.get_output_directory(),')

    replace(plugin / 'hy3dpaint/utils/multiview_utils.py', 'from diffusers import DiffusionPipeline', 'from diffusers import DiffusionPipeline, AutoencoderKL')
    replace(plugin / 'hy3dpaint/utils/multiview_utils.py', '            torch_dtype=torch.float16,', '            torch_dtype=torch.float16,\n            vae=AutoencoderKL.from_pretrained(model_path, subfolder="vae", torch_dtype=torch.float32, local_files_only=True),')
    replace(plugin / 'hy3dpaint/utils/multiview_utils.py', 'pipeline.enable_model_cpu_offload()', 'from diffusers.models.attention_processor import AttnProcessor\n        pipeline.vae.set_attn_processor(AttnProcessor())\n        pipeline.enable_model_cpu_offload()')
    replace(plugin / 'hy3dpaint/hunyuanpaintpbr/pipeline.py', 'latents = posterior.sample() * self.vae.config.scaling_factor', 'latents = (posterior.sample() * self.vae.config.scaling_factor).to(dtype=self.unet.dtype)')
    replace(plugin / 'hy3dpaint/hunyuanpaintpbr/pipeline.py', 'self.vae.decode(latents / self.vae.config.scaling_factor,', 'self.vae.decode(latents.to(dtype=self.vae.dtype) / self.vae.config.scaling_factor,')
    replace(plugin / 'hy3dpaint/hunyuanpaintpbr/pipeline.py', 'self.vae.encode(images.to(dtype))', 'self.vae.encode(images.to(device=self._execution_device, dtype=dtype))')
    replace(plugin / 'hy3dpaint/utils/multiview_utils.py', 'self.pipeline.enable_vae_slicing()', 'self.pipeline.vae.enable_slicing()')
    replace(plugin / 'hy3dpaint/utils/multiview_utils.py', 'self.pipeline.enable_vae_tiling()', 'self.pipeline.vae.enable_tiling()')
    replace(plugin / 'hy3dpaint/utils/multiview_utils.py',
            '            use_fast=False',
            '            use_fast=False,\n            trust_remote_code=True,\n            local_files_only=True')


def install(uv):
    if os.geteuid() != 0:
        raise RuntimeError('Apply the comfyui-paint role tag through setup-pane')
    manifest = json.loads((ROOT / 'paint-sources.json').read_text())
    if not PLUGIN.exists():
        run('git', 'clone', '--filter=blob:none', '--no-checkout', manifest['repository'], str(PLUGIN))
        run('git', '-C', str(PLUGIN), 'checkout', '--detach', manifest['commit'])
    head = run('git', '-C', str(PLUGIN), 'rev-parse', 'HEAD', capture_output=True, text=True).stdout.strip()
    if head != manifest['commit']:
        raise RuntimeError('Installed paint source differs from the pinned commit')
    lock = ROOT.parent.parent / 'roles/comfyui/files/paint-requirements.lock'
    run(uv, 'pip', 'install', '--python', sys.executable, '--require-hashes', '--index-strategy', 'unsafe-best-match', '-r', str(lock))
    patch()
    sdk = Path(importlib.util.find_spec('_rocm_sdk_devel').origin).parent
    env = dict(os.environ, ROCM_HOME=str(sdk), ROCM_PATH=str(sdk), PYTORCH_ROCM_ARCH='gfx1100', MAX_JOBS='4',
               PATH=f'{sdk}/bin:{sdk}/lib/llvm/bin:{Path(sys.executable).parent}:{os.environ["PATH"]}')
    fingerprint = hashlib.sha256(lock.read_bytes() + (ROOT / 'paint-sources.json').read_bytes() + python_inspect.getsource(install).encode()).hexdigest()
    marker = Path('/etc/comfyui/paint-build.json')
    needs_build = (not marker.exists() or json.loads(marker.read_text())['fingerprint'] != fingerprint
                   or any(importlib.util.find_spec(name) is None for name in ['custom_rasterizer_kernel', 'mesh_inpaint_processor']))
    if needs_build:
        for relative in ['hy3dpaint/custom_rasterizer', 'hy3dpaint/DifferentiableRenderer']:
            run(uv, 'pip', 'install', '--python', sys.executable, '--no-build-isolation', '--no-deps', str(PLUGIN / relative), env=env)
        marker.write_text(json.dumps({'fingerprint': fingerprint, 'commit': head}, indent=2) + '\n')
    run(uv, 'pip', 'check', '--python', sys.executable)
    print(json.dumps({'installed': str(PLUGIN), 'native_extensions_built': needs_build}), flush=True)


def download():
    from models import download as get_model
    manifest = json.loads((ROOT / 'paint-models.json').read_text())
    if manifest['root'] != str(WEIGHTS):
        raise RuntimeError('Unexpected paint model root')
    for item in manifest['models']:
        path = WEIGHTS / item['path']
        if not path.is_relative_to(WEIGHTS) or '..' in path.parts:
            raise ValueError(path)
        get_model(path, item)


def validate():
    import numpy as np
    import torch
    import trimesh
    import custom_rasterizer
    import mesh_inpaint_processor
    import pymeshlab
    import meshlib.mrmeshpy
    if torch.__version__ != '2.11.0+rocm7.14.1' or not torch.cuda.is_available():
        raise RuntimeError('The pinned ROCm runtime is unavailable')
    uvmesh = trimesh.creation.icosphere(subdivisions=1).unwrap()
    assert len(uvmesh.visual.uv) == len(uvmesh.vertices)
    assert np.isfinite(uvmesh.visual.uv).all()
    pos = torch.tensor([[[-0.8, -0.8, 0.0, 1.0], [0.8, -0.8, 0.0, 1.0], [0.0, 0.8, 0.0, 1.0]]], device='cuda')
    tri = torch.tensor([[0, 1, 2]], dtype=torch.int32, device='cuda')
    ids, bary = custom_rasterizer.rasterize(pos, tri, [64, 64])
    torch.cuda.synchronize()
    covered = ids > 0
    assert int(covered.sum()) > 500
    assert torch.isfinite(bary).all()
    assert torch.allclose(bary[covered].sum(-1), torch.ones_like(bary[covered].sum(-1)), atol=1e-4)
    sys.path.insert(0, str(APP))
    sys.path.insert(0, str(PLUGIN))
    sys.argv = [sys.argv[0]]
    from hy3dpaint.textureGenPipeline import Hunyuan3DPaintPipeline, Hunyuan3DPaintConfig
    from hy3dpaint.hunyuanpaintpbr.pipeline import HunyuanPaintPipeline
    assert callable(mesh_inpaint_processor.meshVerticeInpaint)
    print(json.dumps({'uv_unwrap': True, 'rasterizer_pixels': int(covered.sum()), 'inpaint_extension': True, 'paint_imports': True, 'torch': torch.__version__}), flush=True)


def generate():
    from client import Client
    import struct
    image = Path(os.environ['IMAGE']).resolve(strict=True)
    mesh = Path(os.environ['MESH']).resolve(strict=True)
    view_size = int(os.environ['VIEW_SIZE'])
    if view_size not in (512, 768):
        raise ValueError('VIEW_SIZE must be 512 or 768')
    output = Path(os.environ['OUTPUT']).resolve()
    client = Client('http://127.0.0.1:8188')
    queue = client.get('/queue')
    if queue['queue_running'] or queue['queue_pending']:
        raise RuntimeError('Texture validation requires an idle queue')
    output.mkdir(parents=True, exist_ok=False)
    response = client.http.post(client.url + '/free', json={'unload_models': True, 'free_memory': True}, timeout=30)
    response.raise_for_status()
    name = client.upload(image)
    graph = json.loads((ROOT / 'workflows/paint-api.json').read_text())
    graph['5']['inputs']['view_size'] = view_size
    graph['1']['inputs']['image'] = name
    graph['2']['inputs']['glb_path'] = str(mesh)
    graph['7']['inputs']['output_mesh_name'] = output.name
    graph['8']['inputs']['filename_prefix'] = '3D/' + output.name
    report = client.generate(graph, output, 'paint')
    for item in report['files']:
        content = Path(item['path']).read_bytes()
        length = struct.unpack_from('<I', content, 12)[0]
        doc = json.loads(content[20:20 + length])
        assert doc.get('textures'), 'No textures in exported GLB'
        assert all('TEXCOORD_0' in primitive['attributes'] for m in doc['meshes'] for primitive in m['primitives']), 'Missing UVs'
        assert any('baseColorTexture' in m.get('pbrMetallicRoughness', {}) and 'metallicRoughnessTexture' in m.get('pbrMetallicRoughness', {}) for m in doc['materials']), 'Missing PBR texture maps'
        item['textures'] = len(doc['textures'])
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report['files'], indent=2), flush=True)


def pipeline_check():
    from client import Client, VramSampler
    from PIL import Image
    import time
    import trimesh
    import torch
    image_path = Path(os.environ['IMAGE']).resolve(strict=True)
    mesh_path = Path(os.environ['MESH']).resolve(strict=True)
    output = Path(os.environ['OUTPUT']).resolve()
    output.mkdir(parents=True, exist_ok=False)
    client = Client('http://127.0.0.1:8188')
    queue = client.get('/queue')
    if queue['queue_running'] or queue['queue_pending']:
        raise RuntimeError('Texture validation requires an idle queue')
    response = client.http.post(client.url + '/free', json={'unload_models': True, 'free_memory': True}, timeout=30)
    response.raise_for_status()
    staged = output / 'source'
    staged.mkdir()
    shutil.copytree(PLUGIN / 'hy3dpaint', staged / 'hy3dpaint', ignore=shutil.ignore_patterns('dist', 'build', '*.egg-info', '__pycache__'))
    shutil.copyfile(PLUGIN / 'nodes.py', staged / 'nodes.py')
    patch(staged)
    sys.path.insert(0, str(APP))
    sys.path.insert(0, str(staged))
    sys.argv = [sys.argv[0]]
    from hy3dpaint.textureGenPipeline import Hunyuan3DPaintPipeline, Hunyuan3DPaintConfig
    mesh = trimesh.load(mesh_path, force='mesh')
    mesh = mesh.simplify_quadric_decimation(face_count=50000)
    reference = Image.open(image_path).convert('RGBA')
    rgb = Image.new('RGB', reference.size, 'white')
    rgb.paste(reference, mask=reference.getchannel('A'))
    azims, elevs, weights = [0, 90, 180, 270, 0, 180], [0, 0, 0, 0, 90, -90], [1, 0.1, 0.5, 0.1, 0.05, 0.05]
    config = Hunyuan3DPaintConfig(512, azims, elevs, weights, 1.3, 2048)
    start = time.monotonic()
    with VramSampler() as vram, torch.inference_mode():
        pipeline = Hunyuan3DPaintPipeline(config)
        albedo, mr, normals, positions = pipeline(mesh=mesh, image_path=rgb, num_steps=10, guidance_scale=3.0, unwrap=True, seed=42)
        for kind, images in [('albedo', albedo), ('mr', mr), ('normal', normals), ('position', positions)]:
            for index, picture in enumerate(images):
                picture.save(output / f'{kind}-{index}.png')
        albedo_tex, mask, mr_tex, mr_mask = pipeline.bake_from_multiview(albedo, mr, elevs, azims, weights)
        albedo_tex, mr_tex = pipeline.inpaint(albedo_tex, mask, mr_tex, mr_mask, True, 'NS')
        pipeline.set_texture_albedo(albedo_tex)
        pipeline.set_texture_mr(mr_tex)
        result = pipeline.save_mesh(str(output / 'character.obj'))
        pipeline.clean_memory()
    report = {'seconds': time.monotonic() - start, 'vram': vram.report(), 'glb': result, 'mesh': str(mesh_path), 'image': str(image_path)}
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2), flush=True)


def vae_check():
    import torch
    import numpy as np
    from PIL import Image
    from diffusers import AutoencoderKL
    output = Path(os.environ['OUTPUT'])
    output.mkdir(parents=True, exist_ok=False)
    reference = Image.open(os.environ['IMAGE']).convert('RGBA').resize((512, 512))
    rgb = Image.new('RGB', reference.size, 'white')
    rgb.paste(reference, mask=reference.getchannel('A'))
    original = torch.from_numpy(np.array(rgb).copy()).permute(2, 0, 1).unsqueeze(0).float() / 127.5 - 1
    vae = AutoencoderKL.from_pretrained(WEIGHTS / 'paint', subfolder='vae', torch_dtype=torch.float32, local_files_only=True).eval()
    results = {}
    with torch.inference_mode():
        for name, device, miopen in [('cpu', 'cpu', True), ('gpu', 'cuda', True), ('gpu-native', 'cuda', False), ('gpu-bmm', 'cuda', True)]:
            torch.backends.cudnn.enabled = miopen
            if name == 'gpu-bmm':
                from diffusers.models.attention_processor import AttnProcessor
                vae.set_attn_processor(AttnProcessor())
            vae.to(device)
            latent = vae.encode(original.to(device)).latent_dist.mode()
            decoded = vae.decode(latent).sample.cpu()
            results[name] = (latent.cpu(), decoded)
            picture = (decoded[0].permute(1, 2, 0).clamp(-1, 1).numpy() * 127.5 + 127.5).astype(np.uint8)
            Image.fromarray(picture).save(output / f'{name}.png')
    report = {name: {'latent_mae': (value[0] - results['cpu'][0]).abs().mean().item(), 'image_mae': (value[1] - results['cpu'][1]).abs().mean().item(), 'image_max': (value[1] - results['cpu'][1]).abs().max().item()} for name, value in results.items()}
    (output / 'report.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2), flush=True)


def remote(action):
    command = ['make', '-C', '/home/system/wip/setup-system/utils/comfyui', action]
    command.extend(f'{key}={os.environ[key]}' for key in ['MESH', 'IMAGE', 'OUTPUT'])
    if action == 'paint-generate':
        command.append(f'VIEW_SIZE={os.environ["VIEW_SIZE"]}')
    run('ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ServerAliveInterval=30', 'holly', shlex.join(command))


def collect():
    remote = Path(os.environ['OUTPUT'])
    if not remote.is_absolute() or remote.name in {'', '.', '..'}:
        raise ValueError('OUTPUT must be the absolute remote run directory')
    destination = ROOT / '.runtime' / remote.name
    if destination.exists():
        raise RuntimeError(f'Collection destination already exists: {destination}')
    run('scp', '-r', f'holly:{remote}', str(destination))
    print(destination)


def deploy_review():
    chunks = []
    for file in FILES:
        result = subprocess.run(['ssh', '-T', '-o', 'BatchMode=yes', 'holly',
                                 'bash -c ' + shlex.quote(f'if test -f ~/wip/setup-system/{file}; then cat ~/wip/setup-system/{file}; else exit 44; fi')],
                                capture_output=True, text=True)
        if result.returncode not in {0, 44}:
            raise RuntimeError(result.stderr)
        before = result.stdout if result.returncode == 0 else ''
        after = (ROOT.parent.parent / file).read_text()
        chunks.extend(difflib.unified_diff(before.splitlines(keepends=True), after.splitlines(keepends=True),
                                         fromfile=f'a/{file}' if result.returncode == 0 else '/dev/null', tofile=f'b/{file}'))
    path = ROOT / '.runtime/holly-paint.patch'
    path.write_text(''.join(line if line.endswith('\n') else line + '\n\\ No newline at end of file\n' for line in chunks))
    print(path.read_text())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['source', 'metadata', 'inspect', 'status', 'generate', 'remote-generate', 'pipeline-check', 'remote-check', 'vae-check', 'remote-vae', 'collect', 'install', 'download', 'validate', 'deploy-review'])
    parser.add_argument('--uv')
    args = parser.parse_args()
    if args.action == 'install':
        install(args.uv)
    else:
        {'source': source, 'metadata': metadata, 'inspect': inspect, 'status': status, 'generate': generate, 'remote-generate': lambda: remote('paint-generate'), 'pipeline-check': pipeline_check, 'vae-check': vae_check, 'remote-vae': lambda: remote('paint-vae-check'), 'remote-check': lambda: remote('paint-pipeline-check'), 'collect': collect, 'download': download, 'validate': validate, 'deploy-review': deploy_review}[args.action]()


if __name__ == '__main__':
    main()
