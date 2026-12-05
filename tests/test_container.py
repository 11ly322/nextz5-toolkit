# -*- coding: utf-8 -*-
import struct
import unittest

from z5toolkit import core


class ContainerTest(unittest.TestCase):
    def test_crc_vector(self):
        # poly 0x1021, init 0, no reflection: the XMODEM/CCITT variant used by the camera
        self.assertEqual(core.crc16(b'123456789'), 0x31C3)

    def test_synthetic_container_roundtrip(self):
        payload = bytes(range(256)) * 8
        module = payload + core.crc16(payload).to_bytes(2, 'big')
        name = b'eg1650_015001.bi'
        offset = 0x30 + 32
        body = bytearray(b' ' * 0x20)
        body += struct.pack('>II', 1, 48 + 32) + bytes(8)
        body += struct.pack('>16sII', name, offset, len(module)) + bytes(8)
        body += module
        body += core.crc16(bytes(body)).to_bytes(2, 'big')
        body += bytes(14)
        self.assertEqual(core.crc16(bytes(body)), 0)

        mask = core.build_mask(core.load_masks())
        encrypted = bytearray(body)
        encrypted[0x20:] = core._xor(bytes(body[0x20:]), 0x20, mask)
        raw = bytes(0x20) + bytes(encrypted)

        plain = core.decrypt_package(raw)
        self.assertEqual(plain, bytes(body))
        modules = core.parse_modules(plain)
        self.assertEqual(modules[0]['name'], 'eg1650_015001.bi')
        self.assertEqual(modules[0]['offset'], offset)
        self.assertEqual(plain[offset:offset + len(module)], module)

    def test_bad_package_rejected(self):
        with self.assertRaises(core.ToolkitError):
            core.decrypt_package(b'not a firmware package')


if __name__ == '__main__':
    unittest.main()
