import json
from contextlib import nullcontext
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from rfatlas.config import Config
from rfatlas.validation import worker


class LiveValidationFailureTests(unittest.TestCase):
    def test_initialization_failure_still_writes_failure_and_releases_lock(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            with patch('rfatlas.config.load_config',return_value=Config(root)), patch('rfatlas.runtime.RuntimeSupervisor',side_effect=RuntimeError('test startup failure')), patch('rfatlas.hardware.RTLBackend.lock',return_value=nullcontext()):
                code=worker(root,60,104300000,0)
            result=json.loads((root/'result.json').read_text())
            self.assertEqual(code,1);self.assertEqual(result['status'],'FAILED')
            self.assertIn('test startup failure',result['error'])
            self.assertTrue(result['receiver_released']);self.assertFalse(result['validation_passed'])
            self.assertFalse(result['raw_iq_recording']);self.assertFalse(result['continuous_audio_recording'])
