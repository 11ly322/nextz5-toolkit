# -*- coding: utf-8 -*-
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from z5toolkit import core, loadout, lut_convert

DATA = Path(__file__).resolve().parent.parent / 'data'
MAIN_LUT = DATA / 'mainline/card/LUT/2.WL3'
LEGACY_LUT = DATA / 'legacy/card/LUT/2.WL3L'
SOUND = DATA / 'mainline/card/SHUTTER/1.WAV'


class LoadoutTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='z5-loadout-'))
        self.root = self.tmp / 'app'
        self.lo = loadout.Loadout(self.root)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_import_copies_into_assets_and_stores_relative_name(self):
        item = self.lo.import_asset(MAIN_LUT, name='胶片 A')
        self.assertEqual(item.kind, 'lut')
        self.assertTrue((self.root / 'custom_assets' / item.file).is_file())
        raw = json.loads((self.root / 'config.json').read_text(encoding='utf-8'))
        self.assertEqual(raw['inventory'][0]['file'], item.file)
        self.assertNotIn(str(MAIN_LUT), (self.root / 'config.json').read_text(encoding='utf-8'))

    def test_equip_one_item_to_multiple_lut_slots(self):
        item = self.lo.import_asset(MAIN_LUT, name='胶片 A')
        self.lo.equip('lut', '1', item.id, 'mainline-b113')
        self.lo.equip('lut', '3', item.id, 'mainline-b113')
        self.assertEqual(self.lo.summary('mainline-b113')['lut_custom'], 2)
        r1 = self.lo.resolve_slot_asset('lut', '1', 'mainline-b113')
        r3 = self.lo.resolve_slot_asset('lut', '3', 'mainline-b113')
        self.assertTrue(r1.custom and r3.custom)
        self.assertEqual(r1.target_rel, 'LUT/1.WL3')
        self.assertEqual(r3.target_rel, 'LUT/3.WL3')
        self.assertEqual(r1.source, r3.source)

    def test_unequip_restores_default(self):
        item = self.lo.import_asset(MAIN_LUT)
        self.lo.equip('lut', '2', item.id, 'mainline-b113')
        self.lo.unequip('lut', '2')
        self.assertFalse(self.lo.resolve_slot_asset('lut', '2', 'mainline-b113').custom)
        self.assertEqual(self.lo.summary('mainline-b113')['lut_custom'], 0)

    def test_legacy_slot_only_accepts_wl3l(self):
        item = self.lo.import_asset(MAIN_LUT)
        with self.assertRaises(loadout.LoadoutError):
            self.lo.equip('lut', '1', item.id, 'legacy-1.9.2')
        item2 = self.lo.import_asset(LEGACY_LUT)
        self.lo.equip('lut', '1', item2.id, 'legacy-1.9.2')
        self.assertEqual(self.lo.resolve_slot_asset('lut', '1', 'legacy-1.9.2').target_rel, 'LUT/1.WL3L')

    def test_sound_slots_and_preview(self):
        item = self.lo.import_asset(SOUND, name='快门 A')
        self.lo.equip('sound', '5', item.id, 'mainline-b113')
        self.assertEqual(self.lo.summary('mainline-b113')['sound_custom'], 1)
        self.assertEqual(self.lo.resolve_slot_asset('sound', '5', 'mainline-b113').target_rel,
                         'SHUTTER/5.WAV')
        self.assertEqual(self.lo.preview_path(item.id), self.root / 'custom_assets' / item.file)

    def test_cube_conversion_both_profiles(self):
        cube = self.tmp / 'look.cube'
        lines = ['LUT_3D_SIZE 2']
        for b in (0, 1):
            for g in (0, 1):
                for r in (0, 1):
                    lines.append('%d %d %d' % (r, g, b))
        cube.write_text('\n'.join(lines), encoding='utf-8')
        item = self.lo.import_asset(cube, name='立方体')
        self.lo.equip('lut', '4', item.id, 'mainline-b113')
        main = self.lo.resolve_slot_asset('lut', '4', 'mainline-b113')
        self.assertEqual(main.source.suffix.lower(), '.wl3')
        self.assertGreater(main.source.stat().st_size, 29500)
        lut_convert.validate_core(main.source.read_bytes())
        self.lo.equip('lut', '4', item.id, 'legacy-1.9.2')
        legacy = self.lo.resolve_slot_asset('lut', '4', 'legacy-1.9.2')
        self.assertEqual(legacy.source.stat().st_size, 29500)
        lut_convert.validate_core(legacy.source.read_bytes(), allow_wrapped=False)

    def test_reset_slots_keeps_inventory(self):
        item = self.lo.import_asset(SOUND)
        self.lo.equip('sound', '1', item.id, 'mainline-b113')
        self.lo.reset_slots()
        self.assertEqual(len(self.lo.inventory), 1)
        self.assertEqual(self.lo.sound_slots, {})

    def test_corrupt_json_raises(self):
        (self.root / 'config.json').write_text('{not json', encoding='utf-8')
        with self.assertRaises(loadout.LoadoutError):
            loadout.Loadout(self.root)

    def test_core_write_card_uses_overrides(self):
        lut = self.lo.import_asset(MAIN_LUT, name='Custom 2')
        self.lo.equip('lut', '2', lut.id, 'mainline-b113')
        snd = self.lo.import_asset(SOUND, name='Custom sound')
        self.lo.equip('sound', '3', snd.id, 'mainline-b113')
        dest = self.tmp / 'card'
        core.write_card(dest, True, True, True, None, 'mainline-b113', loadout=self.lo)
        self.assertEqual((dest / 'LUT/2.WL3').read_bytes(), MAIN_LUT.read_bytes())
        self.assertEqual((dest / 'SHUTTER/3.WAV').read_bytes(), SOUND.read_bytes())
        self.assertEqual((dest / 'LUT/1.WL3').read_bytes(),
                         (DATA / 'mainline/card/LUT/1.WL3').read_bytes())

    def test_v2_json_uses_target_path_and_relative_file(self):
        item = self.lo.import_asset(MAIN_LUT, name='胶片 A')
        self.lo.equip('lut', '2', item.id, 'mainline-b113')
        raw = json.loads((self.root / 'config.json').read_text(encoding='utf-8'))
        self.assertEqual(raw['version'], 2)
        entry = raw['slots']['mainline-b113']['LUT/2.WL3']
        self.assertEqual(entry['file'], item.file)
        self.assertEqual(entry['name'], '胶片 A')
        self.assertNotIn(str(MAIN_LUT), (self.root / 'config.json').read_text(encoding='utf-8'))

    def test_slot_targets_match_profile_extensions(self):
        self.assertEqual(loadout.Loadout.slot_target('lut', '2', 'mainline-b113'), 'LUT/2.WL3')
        self.assertEqual(loadout.Loadout.slot_target('lut', '2', 'legacy-1.9.2'), 'LUT/2.WL3L')
        self.assertEqual(loadout.Loadout.slot_target('sound', '5', 'mainline-b113'),
                         'SHUTTER/5.WAV')

    def test_v1_file_is_migrated(self):
        old = self.tmp / 'old'
        (old / 'custom_assets').mkdir(parents=True)
        src = old / 'custom_assets' / 'abcd.wl3'
        src.write_bytes(MAIN_LUT.read_bytes())
        (old / 'loadout.json').write_text(json.dumps({
            'version': 1,
            'inventory': [{'id': 'abcd', 'kind': 'lut', 'name': '旧 LUT',
                           'file': 'abcd.wl3', 'added_at': ''}],
            'lut_slots': {'2': {'type': 'custom', 'id': 'abcd'}},
            'sound_slots': {},
        }, ensure_ascii=False), encoding='utf-8')
        migrated = loadout.Loadout(old)
        self.assertEqual(migrated.slots['mainline-b113']['LUT/2.WL3'], 'abcd')
        self.assertEqual(json.loads((old / 'config.json').read_text(encoding='utf-8'))['version'], 2)

    def test_legacy_loadout_v2_migrates_to_config(self):
        old = self.tmp / 'legacy-v2'
        (old / 'custom_assets').mkdir(parents=True)
        src = old / 'custom_assets' / 'abcd.wl3'
        src.write_bytes(MAIN_LUT.read_bytes())
        (old / 'loadout.json').write_text(json.dumps({
            'version': 2,
            'inventory': [{'id': 'abcd', 'kind': 'lut', 'name': '旧 LUT',
                           'file': 'abcd.wl3', 'added_at': ''}],
            'slots': {'mainline-b113': {'LUT/2.WL3': {'file': 'abcd.wl3', 'name': '旧 LUT'}}},
        }, ensure_ascii=False), encoding='utf-8')
        migrated = loadout.Loadout(old)
        self.assertEqual(migrated.path.name, 'config.json')
        self.assertTrue((old / 'config.json').is_file())
        self.assertTrue((old / 'loadout.json').is_file())
        self.assertEqual(migrated.slots['mainline-b113']['LUT/2.WL3'], 'abcd')

    def test_invalid_extension_rejected(self):
        bad = self.tmp / 'x.txt'
        bad.write_text('x')
        with self.assertRaises(loadout.LoadoutError):
            self.lo.import_asset(bad)


if __name__ == '__main__':
    unittest.main()
