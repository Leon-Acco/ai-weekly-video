"""验证专用知识管线不会改变旧周报的审批行为。"""
import json
import tempfile
import unittest
from pathlib import Path

from weekly_video.checkpoint import is_gate, load_manifest, write_checkpoint


class CheckpointPipelineTests(unittest.TestCase):
    """覆盖默认兼容、显式选择与门禁隔离。"""

    def test_weekly_defaults_remain_gated(self):
        """旧周报的三个既有人工门保持启用。"""
        self.assertEqual(load_manifest()["name"], "weekly-news")
        for stage in ("select", "script", "compose"):
            self.assertTrue(is_gate(stage))

    def test_knowledge_pipeline_is_explicit(self):
        """只有显式声明知识管线的项目采用最终验片模式。"""
        with tempfile.TemporaryDirectory() as root:
            ep = Path(root)
            (ep / "project.json").write_text(json.dumps({"pipeline": "knowledge-daily"}))
            self.assertEqual(load_manifest(ep)["name"], "knowledge-daily")
            self.assertFalse(is_gate("script", ep))
            self.assertTrue(is_gate("compose", ep))
            self.assertNotIn("select", [stage["id"] for stage in load_manifest(ep)["stages"]])

    def test_final_gate_cannot_be_self_completed(self):
        """知识管线最终验片不能被普通 completed 写入跳过。"""
        with tempfile.TemporaryDirectory() as root:
            ep = Path(root)
            (ep / "project.json").write_text(json.dumps({"pipeline": "knowledge-daily"}))
            with self.assertRaises(PermissionError):
                write_checkpoint(ep, "compose", "completed")

    def test_unknown_pipeline_is_rejected(self):
        """管线名称只接受白名单，不允许路径穿越。"""
        with tempfile.TemporaryDirectory() as root:
            ep = Path(root)
            (ep / "project.json").write_text(json.dumps({"pipeline": "../../private"}))
            with self.assertRaises(ValueError):
                load_manifest(ep)


if __name__ == "__main__":
    unittest.main()
