"""Verify I2 on Windows and match device metadata with the exact 10 replaced AOT objects."""
from port import *
import uuid
import verify_ipa
def verify(label,publish=False):
    d=BUILD/label/'mac-out'
    apk=d/'DS2Game-arm64-iOS-0.2.14-I2-LC.ipa'
    symbols=d/'DS2-iOS-I2-LC-symbols.zip'
    info=json.loads((d/('verified-'+label+'.json')).read_text())
    assert v.sha(apk)==info['ipa'] and v.sha(symbols)==info['symbols']
    raw,constants=verify_ipa.verify_data()
    prefix='Payload/DS2Game.app/'
    with zipfile.ZipFile(apk)as z:
        assert z.testzip() is None
        names=z.namelist()
        assert len(set(names))==len(names)
        for name in names:
            assert name.startswith(prefix)
            k=name[len(prefix):]
            assert k in ('DS2Game','Info.plist','_CodeSignature/CodeResources') or (k.startswith('Icon') and k.endswith('.png')) or k in {p.name for p in ASSETS.iterdir() if p.is_file()},k
        for f in ASSETS.iterdir():
            assert f.read_bytes()==z.read(prefix+f.name)
        binary=z.read(prefix+'DS2Game')
        assert raw not in binary and z.getinfo(prefix+'DS2Game').external_attr>>16 & 0o111
        uid=verify_ipa.macho(binary,constants)
        assert uid==info['uuid']
        pl=plistlib.loads(z.read(prefix+'Info.plist'))
        assert [pl['CFBundleIdentifier'],pl['CFBundleShortVersionString'],pl['CFBundleVersion']]==['io.github.ds2port.ios.lc','0.2.14','3']
        assert pl['DS2LCSharedData'] and pl['CFBundleDisplayName']=='DS2 LC' and pl['MinimumOSVersion']=='15.0'
        assert pl['LSSupportsOpeningDocumentsInPlace'] and pl['UIFileSharingEnabled']
        assert not ('UIBackgroundModes' in pl or 'NSMicrophoneUsageDescription' in pl)
        assert b'DS2-I1-LC.start' in binary and b'DS2_I1_RUN' not in binary and b'probe34' not in binary
        assert b'[launch34]' in binary and b'MarkerPatch_Logo' in binary and b'DS2.Launcher.34' in binary
    with zipfile.ZipFile(symbols)as z:
        assert z.testzip() is None
        produced=z.read('objects.txt')
        assert produced==(d/'objects.txt').read_bytes()
        old=(ROOT/'work/build/ios-r1/mac-verify-a/objects.txt').read_text().splitlines()
        now=produced.decode().splitlines()
        assert len(set(now))==len(now)==806
        diff=set(now)-set(old)
        assert diff==set(info['changed']) and len(diff)==10
        units=json.loads((BUILD/label/'aot-units.json').read_text())
        assert sorted(Path(p).name.split('-')[0] for p in diff)==units
        assert uuid.UUID(uid).bytes in z.read('DS2Game.unstripped')[:65536]
        mp=z.read('DS2Game.map')
        for marker in [b'_ios_audio_start',b'_ds2_episode_args',b'_void_dispatch_init',b'_void_input_touchpad_set',b'_ios_open_surface',b'_DS2Prepare',b'_r34_start',b'_r34_interval']:
            assert marker in mp,marker
        linked=z.read('ios.rsp').decode().splitlines()
        assert len(linked)==869 and sum('host-obj/' in x for x in linked)==63
    print('Verified 806 AOT, 63 host, paired symbols, 4 assets',info['ipa'])
    if publish:
        for f in (apk,symbols):
            dest=ROOT/'deliverables'/f.name
            if not dest.exists():shutil.copyfile(f,dest)
            assert v.sha(dest)==v.sha(f)
        save(EV/'ios.json',json.dumps(info,indent=2))
        save(ROOT/'deliverables/SHA256SUMS-iOS-I2.txt',''.join(v.sha(f)+'  '+f.name+'\n' for f in (apk,symbols)))
if __name__=='__main__':verify(sys.argv[1],'--publish' in sys.argv)
