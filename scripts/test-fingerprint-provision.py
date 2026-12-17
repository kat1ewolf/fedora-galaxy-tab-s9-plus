#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The two ways a tablet ends up running on another unit's calibration.

The packaged firmware directory carries the development unit's `calib.dat`,
and the driver uses it whenever this tablet has none of its own.  A reader
calibrated for a different sensor enrols and then never recognises a finger,
which is exactly what the two open reports describe, and nothing in the system
said so.  Both holes that lead there are covered here:

  * the calibration was looked for at one hard-coded path inside EFS, so a
    unit that keeps it anywhere else was never read; and
  * a failure to read the Android runtime out of `super` threw away the
    firmware that had already been collected -- including that calibration --
    leaving the packaged set in charge.

No root, no device, no partitions: the collectors are replaced and only the
decisions are exercised.
"""
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / 'packaging/ubuntu-gts9u-device/usr/libexec/ubuntu-gts9u-fingerprint-provision'
MODULE = runpy.run_path(str(HELPER))
# run_path hands back a copy of the globals; the functions keep the original,
# so a replacement has to go into the dictionary they actually read.
GLOBALS = MODULE['provision'].__globals__


class CalibrationSearch(unittest.TestCase):
    def efs(self, *relative_paths, size=16):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        for relative in relative_paths:
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'x' * size)
        return root

    def find(self, root, limit=1024):
        return MODULE['efs_candidate'](root, MODULE['EFS_CALIBRATION_PATTERNS'], limit)

    def test_the_canonical_path_is_taken_first(self):
        root = self.efs('biometrics/meta/egis_calibration_data.bin',
                        'biometrics/backup/egis_calibration_data.bin')
        self.assertEqual(self.find(root).relative_to(root).as_posix(),
                         'biometrics/meta/egis_calibration_data.bin')

    def test_a_unit_that_keeps_it_elsewhere_is_still_read(self):
        for relative in ('biometrics/meta/egis_calibration_data_0.bin',
                         'biometrics/egis_calibration.bin',
                         'biometrics/sensor/meta/egis_calibration_data.bin',
                         'biometrics/meta/fp_calibration_data.bin'):
            with self.subTest(relative=relative):
                root = self.efs(relative)
                found = self.find(root)
                self.assertIsNotNone(found, relative)
                self.assertEqual(found.relative_to(root).as_posix(), relative)

    def test_nothing_plausible_is_not_a_calibration(self):
        root = self.efs('biometrics/meta/notes.txt', 'wifi/.mac.info')
        self.assertIsNone(self.find(root))

    def test_an_oversized_file_is_refused(self):
        root = self.efs('biometrics/meta/egis_calibration_data.bin', size=4096)
        self.assertIsNone(self.find(root, limit=1024))

    def test_a_directory_with_the_right_name_is_not_taken(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        (root / 'biometrics/meta/egis_calibration_data.bin').mkdir(parents=True)
        self.assertIsNone(self.find(root))

    def test_a_symlink_out_of_the_mount_is_not_taken(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        (root / 'biometrics/meta').mkdir(parents=True)
        outside = root / 'outside.bin'
        outside.write_bytes(b'x' * 16)
        (root / 'biometrics/meta/egis_calibration_data.bin').symlink_to(outside)
        self.assertIsNone(self.find(root))

    def test_the_optical_blob_uses_its_own_patterns(self):
        root = self.efs('biometrics/meta/egoptbds_0.dat')
        found = MODULE['efs_candidate'](root, MODULE['EFS_OPTICAL_PATTERNS'], 1024)
        self.assertIsNotNone(found)


class RuntimeFailureKeepsTheFirmware(unittest.TestCase):
    def provision(self, runtime_error):
        """Run provision() with both collectors replaced; return the report."""
        state = tempfile.TemporaryDirectory()
        self.addCleanup(state.cleanup)
        root = Path(state.name)
        saved = {name: GLOBALS[name] for name in
                 ('STATE', 'PROVENANCE', 'MANIFEST', 'collect_firmware',
                  'collect_runtime', 'current_state', 'ensure_nvm_dirs', 'log',
                  'DEVICE_NODE')}
        self.addCleanup(lambda: GLOBALS.update(saved))

        def collect_firmware(stage, report):
            firmware = stage / 'firmware'
            firmware.mkdir(mode=0o700)
            (firmware / 'calib.dat').write_bytes(b'this unit')
            report['sources']['calib.dat'] = {'from': 'sec_efs:biometrics/meta/x.bin'}

        def collect_runtime(stage, report):
            runtime = stage / 'runtime'
            runtime.mkdir(mode=0o700)
            (runtime / 'bin').mkdir()
            if runtime_error is not None:
                raise runtime_error

        GLOBALS['DEVICE_NODE'] = root
        GLOBALS['STATE'] = root
        GLOBALS['PROVENANCE'] = root / 'provenance.json'
        GLOBALS['MANIFEST'] = root / 'runtime.sha256'
        GLOBALS['collect_firmware'] = collect_firmware
        GLOBALS['collect_runtime'] = collect_runtime
        GLOBALS['current_state'] = lambda: {'firmware': False, 'runtime': False,
                                           'runtime_complete': False, 'provenance': None}
        GLOBALS['ensure_nvm_dirs'] = lambda: None
        GLOBALS['log'] = lambda *_args: None

        error = None
        try:
            MODULE['provision'](force=True)
        except MODULE['ProvisionError'] as raised:
            error = raised
        report = json.loads((root / 'provenance.json').read_text())
        return root, report, error

    def setUp(self):
        if os.geteuid() != 0:
            self.skipTest('provision() refuses to run as anyone but root')

    def test_a_readable_tablet_provisions_both_halves(self):
        root, report, error = self.provision(None)
        self.assertIsNone(error)
        self.assertTrue((root / 'firmware/calib.dat').is_file())
        self.assertTrue((root / 'runtime').is_dir())
        self.assertTrue(report['runtime_complete'])
        self.assertEqual(report['warnings'], [])

    def test_an_unreadable_super_still_leaves_this_unit_calibrated(self):
        # A tablet with no Android any more, or a `super` layout this parser
        # does not know: before, the staged firmware went with it.
        root, report, error = self.provision(
            MODULE['ProvisionError']('super has no vendor partition'))
        self.assertTrue((root / 'firmware/calib.dat').is_file(),
                        'this unit lost its own calibration to a runtime failure')
        self.assertFalse((root / 'runtime').exists())
        self.assertFalse(report['runtime_complete'])
        self.assertTrue(any('Android runtime could not be read' in w
                            for w in report['warnings']), report['warnings'])

    def test_the_owner_is_still_told_it_failed(self):
        root, report, error = self.provision(
            MODULE['ProvisionError']('super has no vendor partition'))
        self.assertIsNotNone(error, 'a half-provisioned tablet reported success')
        self.assertIn('Android runtime', str(error))

    def test_an_operating_system_error_is_caught_too(self):
        root, report, error = self.provision(OSError('loop device unavailable'))
        self.assertTrue((root / 'firmware/calib.dat').is_file())
        self.assertIsNotNone(error)


class BlockPath(type(Path())):
    """A path that passes for a block device, for BY_LABEL."""

    def is_block_device(self):
        return True


class MultiExtentPartitions(unittest.TestCase):
    """One UI can split vendor, system and system_ext into several extents
    of `super` (an SM-X810 on One UI 6.1.1: 3, 7 and 3).  They are mapped
    end to end as one read-only device."""

    def tempdir(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return Path(directory.name)

    def patch(self, **values):
        saved = {name: GLOBALS[name] for name in values}
        self.addCleanup(lambda: GLOBALS.update(saved))
        GLOBALS.update(values)

    def fake_tools(self, fail=None, superblock=b''):
        """Record every command; `dmsetup create` publishes the node with
        `superblock` at 1024; `fail` names a command that fails."""
        calls = []
        mapper, labels = self.tempdir(), self.tempdir()
        (labels / 'super').write_bytes(b'\0' * 4096)

        def fake_run(argv, **kwargs):
            calls.append((list(argv), kwargs.get('input')))
            if argv[0] == fail:
                if fail == 'dmsetup':
                    raise FileNotFoundError(2, 'No such file or directory', 'dmsetup')
                raise subprocess.CalledProcessError(32, argv, '', 'mount failed')
            if argv[:2] == ['dmsetup', 'create']:
                (mapper / argv[-1]).write_bytes(b'\0' * 1024 + superblock.ljust(1024, b'\0'))
            return subprocess.CompletedProcess(argv, 0, '', '')

        self.patch(subprocess=types.SimpleNamespace(
                       run=fake_run, CalledProcessError=subprocess.CalledProcessError),
                   DEV_MAPPER=mapper, BY_LABEL=BlockPath(labels),
                   MOUNT_ROOT=self.tempdir() / 'provision', log=lambda *_args: None)
        return calls

    def test_the_table_lays_the_extents_end_to_end(self):
        table = MODULE['dm_linear_table'](
            '/dev/sda26', [(1048576, 2097152), (10485760, 512), (4096, 1024)], 'vendor')
        self.assertEqual(table.splitlines(), [
            '0 4096 linear /dev/sda26 2048',
            '4096 1 linear /dev/sda26 20480',
            '4097 2 linear /dev/sda26 8',
        ])

    def test_an_extent_that_is_not_whole_sectors_is_refused(self):
        for ranges in ([(100, 512)], [(512, 100)], [(512, 0)]):
            with self.subTest(ranges=ranges):
                with self.assertRaises(MODULE['ProvisionError']):
                    MODULE['dm_linear_table']('/dev/sda26', ranges, 'vendor')

    def test_a_split_partition_goes_to_device_mapper(self):
        self.fake_tools()
        self.patch(parse_lp_metadata=lambda _blob: {
            'vendor': [(4096, 1024), (8192, 512)], 'odm': [(512, 512)]})
        self.assertEqual(MODULE['super_extent']('vendor'),
                         ('dm', [(4096, 1024), (8192, 512)], 'vendor'))
        self.assertEqual(MODULE['super_extent']('odm'), (512, 512, 'odm'))

    def test_the_mapping_is_read_only_and_removed_afterwards(self):
        calls = self.fake_tools()
        mount = MODULE['Mount']('super', extent=('dm', [(4096, 1024), (8192, 512)], 'vendor'))
        node = mount._assemble('/dev/sda26')
        self.assertEqual(Path(node), GLOBALS['DEV_MAPPER'] / 'provision-vendor')
        creates = [(argv, table) for argv, table in calls if argv[:2] == ['dmsetup', 'create']]
        self.assertEqual(len(creates), 1, calls)
        argv, table = creates[0]
        self.assertIn('--readonly', argv)
        device = os.path.realpath('/dev/sda26')
        self.assertEqual(table, '0 2 linear %s 8\n2 1 linear %s 16\n' % (device, device))

        mount._detach()
        self.assertEqual(calls[-1][0], ['dmsetup', 'remove', '--retry', 'provision-vendor'])
        self.assertIsNone(mount.dm)

    def test_a_failed_mount_leaves_no_mapping(self):
        calls = self.fake_tools(fail='mount', superblock=b'\xe2\xe1\xf5\xe0')
        mount = MODULE['Mount']('super', extent=('dm', [(4096, 1024)], 'vendor'))
        with self.assertRaises(MODULE['ProvisionError']):
            mount.__enter__()
        argvs = [argv for argv, _table in calls]
        self.assertIn(['mount', '-o', 'ro,nodev,nosuid,noexec', '-t', 'erofs'], [a[:5] for a in argvs])
        self.assertEqual(argvs[-1], ['dmsetup', 'remove', '--retry', 'provision-vendor'])
        self.assertIsNone(mount.dm)

    def test_an_unknown_filesystem_leaves_no_mapping(self):
        calls = self.fake_tools()
        mount = MODULE['Mount']('super', extent=('dm', [(4096, 1024)], 'vendor'))
        with self.assertRaises(MODULE['ProvisionError']):
            mount.__enter__()
        self.assertEqual(calls[-1][0], ['dmsetup', 'remove', '--retry', 'provision-vendor'])

    def test_no_dmsetup_is_a_provisioning_error(self):
        self.fake_tools(fail='dmsetup')
        mount = MODULE['Mount']('super', extent=('dm', [(4096, 1024)], 'vendor'))
        with self.assertRaises(MODULE['ProvisionError']):
            mount.__enter__()
        self.assertIsNone(mount.dm)


class ImportedOpticalBlob(unittest.TestCase):
    """Where `egoptbds.dat` is not in EFS (One UI 6.1.1 keeps it only in
    Android's /data), a copy imported from there is this unit's own blob
    and is taken before the packaged one."""

    def import_dir(self, create=True):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name) / 'fingerprint-import'
        if create:
            root.mkdir()
        saved = GLOBALS['IMPORTED_FIRMWARE']
        self.addCleanup(lambda: GLOBALS.update(IMPORTED_FIRMWARE=saved))
        GLOBALS['IMPORTED_FIRMWARE'] = root
        return root

    def test_an_imported_blob_is_found(self):
        root = self.import_dir()
        (root / 'egoptbds.dat').write_bytes(b'x' * 16)
        self.assertEqual(MODULE['imported_optical'](), root / 'egoptbds.dat')

    def test_no_import_directory_means_nothing_imported(self):
        self.import_dir(create=False)
        self.assertIsNone(MODULE['imported_optical']())

    def test_an_imported_symlink_is_not_taken(self):
        root = self.import_dir()
        outside = root.parent / 'outside.dat'
        outside.write_bytes(b'x' * 16)
        (root / 'egoptbds.dat').symlink_to(outside)
        self.assertIsNone(MODULE['imported_optical']())

    def test_an_empty_import_is_not_taken(self):
        root = self.import_dir()
        (root / 'egoptbds.dat').write_bytes(b'')
        self.assertIsNone(MODULE['imported_optical']())

    def state(self, source, digest):
        return {'provenance': {'sources': {'egoptbds.dat': {'from': source, 'sha256': digest}}}}

    def test_a_new_import_replaces_the_packaged_blob(self):
        root = self.import_dir()
        (root / 'egoptbds.dat').write_bytes(b'this unit')
        pending = MODULE['optical_import_pending']
        self.assertTrue(pending(self.state('package:/usr/lib/firmware/x', 'other')))
        installed = MODULE['sha256'](root / 'egoptbds.dat')
        self.assertFalse(pending(self.state('imported:%s/egoptbds.dat' % root, installed)))
        self.assertTrue(pending(self.state('imported:%s/egoptbds.dat' % root, 'older')))

    def test_a_blob_from_efs_is_kept(self):
        root = self.import_dir()
        (root / 'egoptbds.dat').write_bytes(b'this unit')
        self.assertFalse(MODULE['optical_import_pending'](
            self.state('sec_efs:biometrics/meta/egoptbds.dat', 'efs copy')))

    def test_nothing_imported_changes_nothing(self):
        self.import_dir(create=False)
        self.assertFalse(MODULE['optical_import_pending'](self.state('package:x', 'other')))


class RuntimeCompleteness(unittest.TestCase):
    """spdaemon's copy of spss_utils' firmware_name only exists once the
    secure service has loaded spss_utils, after provisioning.  A runtime
    without it is complete; otherwise every boot reads `super` again."""

    def installed(self, missing=()):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        state = Path(directory.name)
        runtime = state / 'runtime'
        for name in MODULE['RUNTIME_FILES']:
            if name in missing:
                continue
            (runtime / name).parent.mkdir(parents=True, exist_ok=True)
            (runtime / name).write_bytes(name.encode())
        manifest = state / 'runtime.sha256'
        saved = {name: GLOBALS[name] for name in
                 ('RUNTIME', 'MANIFEST', 'FIRMWARE', 'PROVENANCE')}
        self.addCleanup(lambda: GLOBALS.update(saved))
        GLOBALS.update(RUNTIME=runtime, MANIFEST=manifest,
                       FIRMWARE=state / 'firmware', PROVENANCE=state / 'provenance.json')
        MODULE['write_manifest'](runtime, manifest)
        return runtime

    def test_a_full_runtime_is_complete(self):
        self.installed()
        self.assertTrue(MODULE['current_state']()['runtime_complete'])

    def test_no_spdaemon_cwd_file_yet_is_still_complete(self):
        self.installed(missing=(MODULE['SPDAEMON_CWD_FILE'],))
        self.assertTrue(MODULE['current_state']()['runtime_complete'],
                        'a fresh unit would provision its runtime again at every boot')

    def test_a_missing_daemon_is_not_complete(self):
        self.installed(missing=('bin/spdaemon',))
        self.assertFalse(MODULE['current_state']()['runtime_complete'])

    def test_a_file_missing_from_the_manifest_is_not_complete(self):
        runtime = self.installed()
        GLOBALS['MANIFEST'].write_text(''.join(
            line + '\n' for line in GLOBALS['MANIFEST'].read_text().splitlines()
            if not line.endswith('  bin/spdaemon')))
        self.assertTrue((runtime / 'bin/spdaemon').is_file())
        self.assertFalse(MODULE['current_state']()['runtime_complete'])


if __name__ == '__main__':
    unittest.main(verbosity=1)
