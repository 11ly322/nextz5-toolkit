# -*- coding: utf-8 -*-
import copy
import unittest

from z5toolkit import core


class ProfileManifestTest(unittest.TestCase):
    def test_profiles(self):
        manifest = core.load_firmware_manifest()
        ids = [p['id'] for p in manifest['profiles']]
        self.assertIn('mainline-b113', ids)
        self.assertIn('mainline-c140', ids)
        self.assertIn('legacy-1.9.2', ids)
        self.assertEqual(manifest['protocol']['version'], 1)
        self.assertFalse(manifest['protocol']['connects_to_camera'])

    def test_mainline_target(self):
        p = core.get_profile('mainline-b113')
        self.assertEqual(p['firmware']['sha256'],
                         '2427efaaca7ed4f6d98d08f5757d2b9b52ba6de731bd8383498aae4f3073814f')
        self.assertEqual(p['firmware']['size'], 34614926)
        self.assertEqual(p['card']['sha256'],
                         '8ce36dc9308aa23e420b20a0d2cf01ed4144fefa333f33243626cef7e4e65c4e')
        self.assertEqual(p['card']['size'], 156296)
        self.assertTrue(p['capabilities']['build_firmware'])
        self.assertFalse(p['capabilities']['flash_device'])

    def test_c140_target(self):
        p = core.get_profile('mainline-c140')
        self.assertEqual(p['firmware']['sha256'],
                         'a425a4f3e9ae38252a1f13819cbe982898a6b9c3e5f05572210740c18606743e')
        self.assertEqual(p['firmware']['size'], 34619702)
        self.assertEqual(p['card']['sha256'],
                         '5b48b7f92a3356fc04314667c9e639d676fde744227701d024817954a80aab10')
        self.assertEqual(p['card']['size'], 276884)
        self.assertEqual(p['restore']['sha256'],
                         '1d9742a951ea8a8ebe695fa9bb1f29a3be73e16dfe4a8372d997e903bbc58e98')

    def test_legacy_target(self):
        p = core.get_profile('legacy-1.9.2')
        self.assertEqual(p['firmware']['sha256'],
                         '761620014ac661c477abdc83f5324446af576ba1cd366b8c285942085bc1c505')
        self.assertEqual(p['card']['sha256'],
                         'b78336370edb642396f332ad4b080af1545c588aeaecd9eb42ad37545a97a013')


class PackDataTest(unittest.TestCase):
    def test_mainline_edits_and_appends(self):
        m = core.load_manifest('mainline-b113')
        self.assertEqual(len(m['edits']), 105)
        self.assertIn('font_repack', m)
        appends = core.load_appends(m, 'mainline-b113')
        self.assertEqual(len(appends), 11348)
        self.assertEqual(core.sha256(appends), m['layout']['appends_sha256'])
        self.assertEqual(m['restore']['size'], 34614926)

    def test_legacy_edits_and_appends(self):
        m = core.load_manifest('legacy-1.9.2')
        self.assertEqual(len(m['edits']), 87)
        appends = core.load_appends(m, 'legacy-1.9.2')
        self.assertEqual(len(appends), 7072)
        self.assertEqual(m['restore']['sha256'],
                         '70db6524052df0c86eeb421ee87f6220ca1ec0cc6743219a5f0459937b4fbaee')

    def test_all_card_files_exist(self):
        for pid in ('mainline-c140', 'mainline-b113', 'legacy-1.9.2'):
            m = core.load_manifest(pid)
            root = core.profile_data_dir(pid) / 'card'
            for rel, info in m['card']['files'].items():
                path = root / rel
                self.assertTrue(path.is_file(), '%s missing' % rel)
                self.assertEqual(path.stat().st_size, info['size'], rel)
                self.assertEqual(core.sha256(path.read_bytes()), info['sha256'], rel)

    def test_mainline_lut_and_np3_counts(self):
        files = core.load_manifest('mainline-b113')['card']['files']
        self.assertEqual(len([r for r in files if r.startswith('LUT/')]), 10)
        self.assertEqual(len([r for r in files if r.startswith('NIKON/')]), 4)
        self.assertIn('Z5APP.BIN', files)

    def test_mask(self):
        key = core.load_masks()
        mask = core.build_mask(key)
        self.assertEqual(len(mask), 1 << 24)
        for i in (0, 1, 255, 256, 65535, 65536, (1 << 24) - 1):
            expected = key['T1'][i & 0xFF] ^ key['T2'][(i >> 8) & 0xFF] ^ key['T3'][(i >> 16) & 0xFF]
            self.assertEqual(mask[i], expected, hex(i))


class ProfileValidationTest(unittest.TestCase):
    def setUp(self):
        self.manifest = core.load_manifest('mainline-b113')

    def test_restore_size_mismatch(self):
        bad = copy.deepcopy(self.manifest)
        bad['restore']['size'] -= 2
        with self.assertRaises(core.ToolkitError):
            core.validate_profile(bad, 'test')

    def test_target_size_mismatch(self):
        bad = copy.deepcopy(self.manifest)
        bad['target']['size'] += 1
        with self.assertRaises(core.ToolkitError):
            core.validate_profile(bad, 'test')

    def test_missing_stock(self):
        bad = copy.deepcopy(self.manifest)
        bad.pop('stock')
        with self.assertRaises(core.ToolkitError):
            core.validate_profile(bad, 'test')

    def test_card_module_hash_mismatch(self):
        bad = copy.deepcopy(self.manifest)
        bad['card']['files']['Z5APP.BIN']['sha256'] = '0' * 64
        with self.assertRaises(core.ToolkitError):
            core.validate_profile(bad, 'test')


if __name__ == '__main__':
    unittest.main()
