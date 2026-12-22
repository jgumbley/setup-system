from pathlib import Path
import tempfile
import unittest

import runtime


class MeshPatchTests(unittest.TestCase):
    def source(self):
        return 'def voxel_to_mesh_surfnet():\n    ' + runtime.MESH_CONDITION + '\n        pass\n\ndef preserved():\n    return 42\n'

    def test_idempotent_correction_and_restore_preserve_other_source(self):
        source = self.source()
        corrected = runtime.mesh_source(source)
        self.assertIn(runtime.MESH_CORRECTION, corrected)
        self.assertTrue(corrected.endswith('def preserved():\n    return 42\n'))
        self.assertEqual(runtime.mesh_source(corrected), corrected)
        self.assertEqual(runtime.mesh_source(corrected, restore=True), source)
        self.assertEqual(runtime.mesh_source(source, restore=True), source)

    def test_unknown_source_fails_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'app/comfy_extras/nodes_hunyuan3d.py'
            path.parent.mkdir(parents=True)
            source = 'def voxel_to_mesh_surfnet():\n    return 42\n'
            path.write_text(source)
            with self.assertRaises(RuntimeError):
                runtime.mesh_patch(root)
            self.assertEqual(path.read_text(), source)

    def test_file_patch_and_restore_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'app/comfy_extras/nodes_hunyuan3d.py'
            path.parent.mkdir(parents=True)
            path.write_text(self.source())
            runtime.mesh_patch(root)
            runtime.mesh_patch(root)
            self.assertEqual(path.read_text(), runtime.mesh_source(self.source()))
            runtime.mesh_patch(root, restore=True)
            self.assertEqual(path.read_text(), self.source())
