"""知识板书工具与语言默认值回归测试，不执行模型推理或视频渲染。"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
from bs4 import BeautifulSoup
from PIL import Image

from datetime import datetime, timezone

from types import SimpleNamespace

from weekly_video.knowledge_board import _anchor, _node, _when, _today_in_timezone, _footage, assets, build, cover, init_episode
from weekly_video.tts import run_tts


class KnowledgeToolTests(unittest.TestCase):
    """验证专用项目、几何锚点、编译安全和中文默认行为。"""

    def test_init_does_not_overwrite(self):
        """初始化写明独立管线和日期，再次初始化拒绝覆盖。"""
        with tempfile.TemporaryDirectory() as root:
            source = Path(root) / "note.md"
            source.write_text("# 测试知识", encoding="utf-8")
            ep = Path(root) / "episode"
            init_episode(ep, str(source), "测试主题", "2026-12-01")
            project = json.loads((ep / "project.json").read_text())
            self.assertEqual(project["pipeline"], "knowledge-daily")
            self.assertEqual(project["date"], "2026-12-01")
            self.assertEqual(project["format"]["width"], 1920)
            with self.assertRaises(FileExistsError):
                init_episode(ep, str(source), "别的主题")

    def test_hide_offset_is_not_reveal_offset(self):
        """退出时间用自己的偏移，不错误继承进入时间偏移。"""
        segment = {"cues": [{"local_start": 0}, {"local_start": 3}]}
        spec = {"show": 0, "delay": 0.6, "hide": 1, "hide_delay": 1.1}
        self.assertAlmostEqual(_when(spec, segment), 0.6)
        self.assertAlmostEqual(_when(spec, segment, "hide"), 4.1)

    def test_icon_anchor_accounts_for_label(self):
        """底部连线在标签下方，不穿过文字。"""
        node = {"kind": "book", "x": 100, "y": 200, "w": 220, "h": 200}
        self.assertEqual(_anchor(node, "right"), (334, 300))
        self.assertEqual(_anchor(node, "bottom"), (210, 534))

    def test_node_copy_is_escaped(self):
        """自然语言不能通过图示正文变成可执行脚本。"""
        node = {"id": "one", "kind": "label", "x": 100, "y": 200,
                "w": 400, "h": 100, "label": "<script>alert(1)</script>"}
        rendered = _node(node, "kb01-", "#1263df")
        self.assertIn("&lt;script&gt;", rendered)
        self.assertNotIn("<script>", rendered)

    def test_compiler_hides_arrowhead_until_reveal(self):
        """连线尚未出现时，不遗留SVG marker箭头。"""
        with tempfile.TemporaryDirectory() as root:
            ep = Path(root)
            (ep / "artifacts").mkdir()
            (ep / "assets/audio").mkdir(parents=True)
            (ep / "assets/audio/narration.zh.mp3").write_bytes(b"compile-only-fixture")
            (ep / "project.json").write_text(json.dumps({"title": "编译测试", "date": "2026-12-01"}))
            alignment = {"duration": 3, "audio_seconds": 3, "gap_seconds": 0.4,
                         "segments": [{"id": "hook", "start": 0, "duration": 3,
                                       "cues": [{"local_start": 0, "start": 0, "duration": 3, "text": "测试字幕"}]}]}
            plan = {"version": 1, "style": "technical-board-light", "scenes": [{
                "id": "kb01", "seg": "hook", "title": "测试", "nodes": [
                    {"id": "left", "kind": "book", "x": 120, "y": 300, "w": 220, "h": 200, "label": "资料"},
                    {"id": "right", "kind": "model", "x": 1400, "y": 300, "w": 220, "h": 200, "label": "模型"}],
                "edges": [{"id": "line", "from": "left", "to": "right", "show": 0}], "actions": []}]}
            (ep / "artifacts/narration_alignment.json").write_text(json.dumps(alignment))
            (ep / "artifacts/board_plan.json").write_text(json.dumps(plan))
            (ep / "assets/logo").mkdir()
            mark = Image.new("RGBA", (20,40), (0,0,0,0))
            mark.putpixel((10,20), (0,0,0,255))
            mark.save(ep / "assets/logo/personal-mark.png")
            assets(ep)
            result = build(ep)
            scene = (Path(result["project"]) / "compositions/kb01.html").read_text()
            self.assertIn('id="kb01-line-head"', scene)
            self.assertIn('opacity="0"', scene)
            self.assertNotIn("marker-end=", scene)
            self.assertEqual(result["format"], [1920, 1080])
            profile = yaml.safe_load((Path(__file__).resolve().parent.parent / "styles/ai-knowledge.yaml").read_text())
            intro = profile["cover"]["intro_seconds"]
            self.assertGreater(intro,0)
            self.assertEqual(result["duration"],3+intro)
            document = BeautifulSoup((Path(result["project"])/"index.html").read_text(),"html.parser")
            self.assertEqual(float(document.find(id="cover")["data-start"]),0)
            for ref in ("kb01","captions","identity","narration"):
                self.assertEqual(float(document.find(id=ref)["data-start"]),intro)
            self.assertNotIn("AI 生成",(Path(result["project"])/"compositions/identity.html").read_text())
            self.assertEqual(build(ep)["duration"],3+intro)
            exported = Image.open(cover(ep)["cover"])
            background = Image.open(ep/"assets/knowledge/cover-background.png").convert("RGB")
            x = 1920-profile["layout"]["mark_right"]-112
            y = 1080-profile["layout"]["mark_bottom"]-profile["brand"]["image_height"]-36
            self.assertEqual(exported.getpixel((x,y)),background.getpixel((x,y)))
            # 媒体模式不套双层计时，不把旧教学提示误贴到个人实录。
            (ep/"assets/footage").mkdir()
            (ep/"assets/footage/fixture.mp4").write_bytes(b"compiler-only-fixture")
            plan["scenes"][0].update({"nodes":[],"edges":[],"footage":{"path":"assets/footage/fixture.mp4","privacy_reviewed":True,"fit_duration":True}})
            (ep/"artifacts/board_plan.json").write_text(json.dumps(plan))
            (ep/"project.json").write_text(json.dumps({"title":"录屏测试","date":"2026-12-01","render_mode":"screen-story","teaching_note":""}))
            with patch("weekly_video.knowledge_board.subprocess.run",return_value=SimpleNamespace(stdout=json.dumps({"duration":1.0}))):
                build(ep)
            source_doc = BeautifulSoup((Path(result["project"])/"compositions/kb01.html").read_text(),"html.parser")
            video = source_doc.find("video")
            self.assertTrue(video.has_attr("muted"))
            self.assertAlmostEqual(float(video["data-playback-rate"]),1/3)
            self.assertNotIn("clip",source_doc.find("section").get("class",[]))
            self.assertIn("caption-surface",(Path(result["project"])/"compositions/captions.html").read_text())
            self.assertNotIn("非真实企业制度",(Path(result["project"])/"compositions/identity.html").read_text())

    def test_china_cover_date_uses_utc_plus_eight(self):
        """UTC仍是前一天时，封面按东八区得到正确的今天。"""
        moment = datetime(2026,11,30,16,30,tzinfo=timezone.utc)
        self.assertEqual(_today_in_timezone("Asia/Shanghai",moment),"2026-12-01")

    def test_cover_date_rejects_naive_datetime(self):
        """不允许无时区时间悄悄使用系统默认时区。"""
        with self.assertRaises(ValueError):
            _today_in_timezone("Asia/Shanghai",datetime(2026,11,30,16,30))

    def test_knowledge_tts_defaults_to_chinese_only(self):
        """知识项目不传语言时也不会读取不存在的英文稿。"""
        with tempfile.TemporaryDirectory() as root:
            ep = Path(root)
            (ep / "artifacts").mkdir()
            (ep / "assets/audio/zh").mkdir(parents=True)
            (ep / "project.json").write_text(json.dumps({"pipeline": "knowledge-daily"}))
            (ep / "artifacts/script.zh.json").write_text(json.dumps({"segments": [{"id": "hook", "narration": "测试"}]}))
            (ep / "assets/audio/zh/hook.wav").write_bytes(b"cached-fixture")
            with patch("weekly_video.tts._load_cfg", return_value={"voice": {"zh": {}}}), \
                 patch("weekly_video.tts._tts_one_language", return_value=({}, [])) as synth, \
                 patch("weekly_video.tts.probe_duration", return_value=1):
                result = run_tts(ep)
            self.assertEqual(list(result["languages"]), ["zh"])
            self.assertEqual(synth.call_args.args[0], "zh")


if __name__ == "__main__":
    unittest.main()
