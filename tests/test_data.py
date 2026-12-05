# -*- coding: utf-8 -*-
import unittest

from z5toolkit import core


class DataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = core.load_manifest()
        cls.appends = core.load_appends(cls.manifest)

    def test_manifest_identity(self):
        m = self.manifest
        self.assertEqual(m['schema'], 1)
        self.assertEqual(m['target']['filename'], 'EG165099.BIN')
        self.assertEqual(m['target']['size'], 34610650)
        self.assertEqual(m['target']['sha256'], '761620014ac661c477abdc83f5324446af576ba1cd366b8c285942085bc1c505')
        self.assertEqual(m['restore']['filename'], 'EG165050.BIN')
        self.assertEqual(m['restore']['size'], 34610650)
        self.assertEqual(m['restore']['sha256'], '70db6524052df0c86eeb421ee87f6220ca1ec0cc6743219a5f0459937b4fbaee')
        self.assertEqual(m['stock']['package_sha256'],
                         'efc0ce70dcafdd96c64e95d8d50f6b7f0509fc0c2840b28d12b6f9e4877ee776')

    def test_edits_are_sorted_and_valid(self):
        edits = self.manifest['edits']
        self.assertEqual(len(edits), 87)
        total = 0
        last_end = -1
        for edit in edits:
            offset = int(edit['offset'], 16)
            expected = bytes.fromhex(edit['expected'])
            replacement = bytes.fromhex(edit['replacement'])
            self.assertEqual(len(expected), len(replacement))
            self.assertGreater(len(expected), 0)
            self.assertNotEqual(expected, replacement)
            self.assertGreaterEqual(offset, last_end)
            last_end = offset + len(expected)
            total += len(expected)
        self.assertEqual(total, 780)
        self.assertLessEqual(last_end, self.manifest['layout']['payload_size'])

    def test_appends(self):
        self.assertEqual(len(self.appends), 7072)
        self.assertEqual(core.sha256(self.appends), self.manifest['layout']['appends_sha256'])

    def test_card_files(self):
        files = self.manifest['card']['files']
        self.assertEqual(len(files), 20)
        self.assertEqual(files['Z5APP.BIN']['sha256'],
                         'b78336370edb642396f332ad4b080af1545c588aeaecd9eb42ad37545a97a013')
        for rel, info in files.items():
            path = core.DATA_DIR / 'card' / rel
            self.assertTrue(path.is_file(), rel)
            data = path.read_bytes()
            self.assertEqual(len(data), info['size'], rel)
            self.assertEqual(core.sha256(data), info['sha256'], rel)

    def test_mask(self):
        key = core.load_masks()
        mask = core.build_mask(key)
        self.assertEqual(len(mask), 1 << 24)
        for i in (0, 1, 255, 256, 65535, 65536, (1 << 24) - 1):
            expected = key['T1'][i & 0xFF] ^ key['T2'][(i >> 8) & 0xFF] ^ key['T3'][(i >> 16) & 0xFF]
            self.assertEqual(mask[i], expected, hex(i))

    def test_manifest_hashes_are_hex(self):
        for value in (self.manifest['target']['sha256'], self.manifest['restore']['sha256'],
                      self.manifest['stock']['package_sha256'], self.manifest['stock']['main_sha256']):
            self.assertEqual(len(value), 64)
            int(value, 16)


if __name__ == '__main__':
    unittest.main()
