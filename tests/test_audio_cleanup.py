"""音频前导清理的样本保护、幂等与首词裁剪回归测试。"""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import soundfile as sf

from weekly_video.audio_cleanup import apply_plan
from weekly_video.tts import qc_trim


class AudioCleanupTests(unittest.TestCase):
    """前导处理不能改时长、伤正文或重复淡入。"""

    def make_episode(self, root: str, boundary: float = 0.2) -> tuple[Path, Path]:
        """构造已知PCM波形和显式处理计划。"""
        ep = Path(root)
        (ep/"artifacts").mkdir()
        (ep/"assets/audio/zh").mkdir(parents=True)
        (ep/"artifacts/script.zh.json").write_text(json.dumps({"segments":[{"id":"hook"}]}))
        wav = ep/"assets/audio/zh/hook.wav"
        sf.write(wav, np.sin(np.arange(24000)*0.07)*0.4, 24000, subtype="PCM_32")
        (ep/"artifacts/audio_cleanup_plan.json").write_text(json.dumps({"segments":[{"id":"hook","mute_before_seconds":boundary,"fade_ms":8}]}))
        return ep, wav

    def test_frames_and_body_are_unchanged(self):
        """前导静音和短淡入之外的样本逐个不变。"""
        with tempfile.TemporaryDirectory() as root:
            ep,wav = self.make_episode(root)
            original,rate = sf.read(wav)
            apply_plan(ep)
            actual,_ = sf.read(wav)
            self.assertEqual(len(actual),len(original))
            self.assertTrue(np.all(actual[:4800]==0))
            np.testing.assert_array_equal(actual[4992:],original[4992:])
            self.assertEqual(rate,24000)

    def test_repeated_apply_is_idempotent(self):
        """同一计划重复运行不叠加淡入。"""
        with tempfile.TemporaryDirectory() as root:
            ep,wav = self.make_episode(root)
            apply_plan(ep)
            digest = hashlib.sha256(wav.read_bytes()).hexdigest()
            result = apply_plan(ep)
            self.assertEqual(result["modified"],0)
            self.assertEqual(hashlib.sha256(wav.read_bytes()).hexdigest(),digest)

    def test_changed_plan_uses_original_backup(self):
        """缩短静音边界时从原件恢复，不保留上次多静音的区间。"""
        with tempfile.TemporaryDirectory() as root:
            ep,wav = self.make_episode(root)
            original,_ = sf.read(wav)
            apply_plan(ep)
            path = ep/"artifacts/audio_cleanup_plan.json"
            plan = json.loads(path.read_text())
            plan["segments"][0]["mute_before_seconds"]=0.1
            path.write_text(json.dumps(plan))
            apply_plan(ep)
            actual,_ = sf.read(wav)
            np.testing.assert_array_equal(actual[2592:],original[2592:])

    def test_oversized_boundary_does_not_modify_source(self):
        """超出头部范围的计划拒绝执行。"""
        with tempfile.TemporaryDirectory() as root:
            ep,wav = self.make_episode(root,0.9)
            before = wav.read_bytes()
            with self.assertRaises(ValueError):
                apply_plan(ep)
            self.assertEqual(wav.read_bytes(),before)

    def test_qc_prefix_at_zero_uses_first_word_timestamp(self):
        """首四字匹配在索引0时，从首词裁，不从第四词误裁。"""
        with tempfile.TemporaryDirectory() as root:
            wav = Path(root)/"sample.wav"
            sf.write(wav,np.zeros(24000),24000,subtype="PCM_16")
            target = "先把过程倒回去。"
            words = [SimpleNamespace(word=char,start=0.4+i*0.1,end=0.5+i*0.1) for i,char in enumerate("先把过程")]
            model = SimpleNamespace(transcribe=lambda *args,**kwargs: None)
            with patch.object(model,"transcribe",side_effect=[([SimpleNamespace(words=words)],None),([SimpleNamespace(text=target)],None)]), patch("weekly_video.tts._qc_model",return_value=model):
                result = qc_trim(wav,target)
            self.assertTrue(result["ok"])
            self.assertEqual(sf.info(wav).frames,14880)


if __name__ == "__main__":
    unittest.main()
