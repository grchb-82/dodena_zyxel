import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import test_core
from dodena_zyxel import frontend_install as f

class FrontendTests(unittest.TestCase):
    def test_install_update_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f.install_frontend(root)
            target = root / 'www' / 'dodena_zyxel'
            source = Path(f.__file__).parent / 'frontend'
            self.assertEqual(set(x.name for x in target.iterdir()), set(f.ASSETS))
            for name in f.ASSETS:
                self.assertEqual((target / name).read_bytes(), (source / name).read_bytes())
            keep = target / 'user-file.txt'; keep.write_text('keep')
            first = target / f.ASSETS[0]; first.write_text('old')
            f.install_frontend(root)
            self.assertEqual(first.read_bytes(), (source / first.name).read_bytes())
            stamp = first.stat().st_mtime_ns
            f.install_frontend(root)
            self.assertEqual(first.stat().st_mtime_ns, stamp)
            self.assertEqual(keep.read_text(), 'keep')

    def test_failure_is_nonfatal(self):
        async def executor(*args):
            raise PermissionError('test')
        hass = SimpleNamespace(config=SimpleNamespace(config_dir='/test'), async_add_executor_job=executor)
        with self.assertLogs(f._LOGGER, level='ERROR'):
            asyncio.run(f.async_install_frontend(hass))

    def test_setup_invokes_installer(self):
        async def run():
            with patch.object(f, 'async_install_frontend', new_callable=__import__('unittest').mock.AsyncMock) as install:
                self.assertTrue(await test_core.hubmod.async_setup(None, {}))
                install.assert_awaited_once_with(None)
        asyncio.run(run())
