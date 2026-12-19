import base64
import io
import unittest
import wave

from simbridge.narration import narration_cue, narration_script
from simbridge.viewer.server import (
    default_experiment, run_experiment, speech_engine, synthesize_speech,
)


class TestNarration(unittest.TestCase):
    def test_script_and_embedded_audio(self):
        audio = "data:audio/wav;base64," + base64.b64encode(b"test").decode()
        cue = narration_cue(0, 1, "Observe the ball.", audio=audio)
        script = narration_script([cue], language="en-GB")
        self.assertEqual(script["cues"][0]["audio"], audio)
        spec = default_experiment()
        spec["narration"] = script
        self.assertEqual(run_experiment(spec)["narration"], script)

    def test_invalid_cues(self):
        with self.assertRaises(ValueError):
            narration_cue(1, 1, "Invalid")
        with self.assertRaises(ValueError):
            narration_cue(0, 1, "Invalid", audio="https://example.com/audio")
        with self.assertRaises(ValueError):
            narration_script([narration_cue(0, 2, "First"), narration_cue(1, 3, "Second")])

    def test_cues_cannot_exceed_run(self):
        spec = default_experiment()
        spec["narration"] = narration_script([narration_cue(0, 10, "Too long.")])
        with self.assertRaises(ValueError):
            run_experiment(spec)

    @unittest.skipUnless(speech_engine(), "Local eSpeak is optional")
    def test_local_speech_produces_wav(self):
        audio = synthesize_speech("Gravity changes velocity.", "en-US")
        with wave.open(io.BytesIO(audio)) as clip:
            self.assertGreater(clip.getnframes(), 0)
            self.assertGreater(clip.getframerate(), 0)


if __name__ == "__main__":
    unittest.main()
