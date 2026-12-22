import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import models


class ModelTests(unittest.TestCase):
    def test_pinned_checkpoint_is_managed_without_expanding_clean_scope(self):
        _, entries = models.entries("models.json")
        checkpoint = next(item for path, item in entries if path.parent.name == "checkpoints")
        self.assertEqual(checkpoint["path"], "checkpoints/hunyuan_3d_v2.1.safetensors")
        self.assertEqual(checkpoint["size"], 7365943290)
        self.assertEqual(len(entries), 6)
        with patch.object(Path, "read_text", return_value=self.manifest(path="loras/keep.safetensors")):
            with self.assertRaises(ValueError):
                models.entries("manifest.json")

    def test_z_image_weights_are_pinned_to_an_immutable_revision(self):
        _, entries = models.entries("models.json")
        paths = {path.relative_to("/opt/models").as_posix(): item for path, item in entries}
        diffusion = paths["diffusion_models/z_image_bf16.safetensors"]
        self.assertEqual(diffusion["size"], 12309866400)
        self.assertIn("/resolve/94d47a468ec820d29a5dc09d4642539d76d49542/", diffusion["url"])
        vae = paths["vae/ae.safetensors"]
        self.assertEqual(vae["size"], 335304388)
        self.assertIn("/resolve/94d47a468ec820d29a5dc09d4642539d76d49542/", vae["url"])

    def manifest(self, root="/opt/models", path="vae/example.safetensors"):
        return json.dumps({"root": root, "models": [{"path": path,
            "url": "https://huggingface.co/example/resolve/commit/example.safetensors",
            "sha256": "a" * 64, "size": 20}]})

    def test_rejects_broad_or_escaping_clean_paths(self):
        for root, path in (("/", "vae/example.safetensors"),
                           ("/opt/models", "../example.safetensors"),
                           ("/opt/models", "/home/system/example.safetensors"),
                           ("/opt/models", "vae")):
            with self.subTest(root=root, path=path), patch.object(Path, "read_text", return_value=self.manifest(root, path)):
                with self.assertRaises(ValueError):
                    models.entries("manifest.json")

    def test_rejects_symlinked_destinations(self):
        with patch.object(Path, "read_text", return_value=self.manifest()), \
                patch.object(Path, "resolve", return_value=Path("/home/system/private.safetensors")):
            with self.assertRaises(ValueError):
                models.entries("manifest.json")

    def test_existing_corrupt_model_is_preserved(self):
        with tempfile.TemporaryDirectory(dir=".runtime") as directory:
            target = Path(directory) / "example.safetensors"
            target.write_bytes(b"old weights")
            item = {"size": 11, "sha256": "0" * 64}
            with self.assertRaises(RuntimeError):
                models.download(target, item)
            self.assertEqual(target.read_bytes(), b"old weights")

    def test_complete_verified_partial_is_promoted_without_network(self):
        content = b"verified model"
        item = {"size": len(content), "sha256": hashlib.sha256(content).hexdigest()}
        with tempfile.TemporaryDirectory(dir=".runtime") as directory:
            target = Path(directory) / "example.safetensors"
            target.with_suffix(".safetensors.part").write_bytes(content)
            with patch.object(models.subprocess, "run", side_effect=AssertionError("Unexpected download")):
                self.assertTrue(models.download(target, item))
                self.assertFalse(models.download(target, item))
            self.assertEqual(target.read_bytes(), content)


class WorkflowTests(unittest.TestCase):
    def test_native_graphs_have_valid_links(self):
        for path in Path("workflows").glob("*-api.json"):
            with self.subTest(path=path):
                graph = json.loads(path.read_text())
                for node in graph.values():
                    for value in node["inputs"].values():
                        if isinstance(value, list):
                            self.assertIn(value[0], graph)
                            self.assertIsInstance(value[1], int)
                if "reference" in path.name:
                    self.assertEqual(graph["3"]["inputs"]["vae_name"], "flux2-vae-klein.safetensors")
                    self.assertEqual(graph["17"]["class_type"], "ReferenceLatent")
                    self.assertEqual(graph["18"]["class_type"], "ReferenceLatent")

    def test_z_image_workflow_matches_pinned_weights(self):
        graph = json.loads(Path("workflows/z-image-api.json").read_text())
        self.assertEqual(graph["1"]["inputs"]["unet_name"], "z_image_bf16.safetensors")
        self.assertEqual(graph["2"]["inputs"]["clip_name"], "qwen_3_4b.safetensors")
        self.assertEqual(graph["2"]["inputs"]["type"], "qwen_image")
        self.assertEqual(graph["3"]["inputs"]["vae_name"], "ae.safetensors")
        self.assertEqual(graph["6"]["inputs"]["cfg"], 1.0)
        self.assertEqual(graph["6"]["inputs"]["sampler_name"], "euler")

    def test_ernie_image_standard_defaults(self):
        graph = json.loads(Path("workflows/text-to-image-api.json").read_text())
        self.assertEqual(graph["1"]["inputs"], {
            "unet_name": "ernie-image.safetensors", "weight_dtype": "default"})
        self.assertEqual(graph["2"]["inputs"]["clip_name"], "ministral-3-3b.safetensors")
        self.assertEqual(graph["3"]["inputs"]["vae_name"], "flux2-vae.safetensors")
        self.assertEqual(graph["5"]["inputs"], {"width": 1376, "height": 768, "batch_size": 1})
        self.assertEqual(graph["6"]["inputs"]["noise_seed"], 42)
        self.assertEqual(graph["7"]["inputs"]["sampler_name"], "euler")
        self.assertEqual(graph["8"]["inputs"]["scheduler"], "simple")
        self.assertEqual(graph["8"]["inputs"]["steps"], 50)
        self.assertEqual(graph["8"]["inputs"]["denoise"], 1.0)
        self.assertEqual(graph["10"]["inputs"]["cfg"], 4.0)

    def test_ernie_sampling_uses_default_character_adapter(self):
        graph = json.loads(Path("workflows/text-to-image-api.json").read_text())
        adapter = graph["14"]
        self.assertEqual(adapter["class_type"], "LoraLoaderModelOnly")
        self.assertEqual(adapter["inputs"], {
            "model": ["1", 0], "lora_name": "antigone/antigone-ernie-step500.safetensors",
            "strength_model": 1.0})
        # Both consumers must receive the adapted model, not bypass it.
        self.assertEqual(graph["8"]["inputs"]["model"], ["14", 0])
        self.assertEqual(graph["10"]["inputs"]["model"], ["14", 0])


if __name__ == "__main__":
    unittest.main()
