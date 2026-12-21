"""Verify both mobile packages and assemble the fixed R0.85 formal release."""

import json
import plistlib
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

import markdown

from package_ios_i13 import APP, ROOT, checksums, entry
from patch_ds2_clflush import verify_fixed


BUILDS = ROOT / "work/build/r09"
DIST = ROOT / "deliverables/R0.85"
DOCS = ROOT / "docs/versions"
ANDROID = "SomJs-DS2-Android-arm64-0.85.apk"
IOS_SOURCE = "SomJs-DS2-arm64-iOS-0.85-R0.9-LC.ipa"
IOS = "SomJs-DS2-arm64-iOS-0.85-R0.85-LC.ipa"
RELEASE_TITLE = "R0.85"


def android():
    base = BUILDS / "android/t2"
    report = json.loads((base / "package.json").read_text(encoding="utf-8"))
    data = (base / ANDROID).read_bytes()
    assert entry(data) == {key: report[key] for key in ('bytes', 'sha256')}
    assert report['version'] == '0.85' and report['code'] == 67
    previous = json.loads((DOCS / "R64.json").read_text(encoding="utf-8"))
    native = 'lib/arm64-v8a/libds2.so'
    assert report['signer'] == previous['signer'] and report['entries'][native] == previous['nativeSha256']
    with ZipFile(base / ANDROID) as archive:
        assert archive.testzip() is None
        verify_fixed(archive.read(native))
        for profile in ('somjs', 'dv'):
            defaults = json.loads(archive.read(f'assets/controls/{profile}.json'))
            assert defaults['flightMode'] == 'follow' and defaults['flightActions'] == [10, 3, 6, 5]
    return data, {'packageId': previous['appId'], 'build': 67, 'signer': report['signer'],
                  'hostChecksPerProfile': 49}


def ios():
    base = BUILDS / "ios/hud-mac-out"
    report = json.loads((base / "artifact-sha256.json").read_text(encoding="utf-8"))
    objects = json.loads((base / "object-verification.json").read_text(encoding="utf-8"))
    data = (base / IOS_SOURCE).read_bytes()
    assert entry(data) == report['artifacts'][IOS_SOURCE]
    assert report['strict_ad_hoc'] and report['ipa_crc_ok'] and report['symbols_crc_ok']
    assert objects['aot_count'] == 806 and objects['aot_unchanged'] and objects['host_count'] == 71
    assert set(objects['host_changes']) == {'DS2CompactPad.m', 'ios_screen.m'}
    with ZipFile(base / IOS_SOURCE) as archive:
        assert archive.testzip() is None
        info = plistlib.loads(archive.read(APP + 'Info.plist'))
        assert (info['CFBundleShortVersionString'], info['CFBundleVersion'], info['CFBundleIdentifier']) == (
            '0.85', '23', 'com.somjs.ds2.ios.lc')
        assert b'Follow ground' in archive.read(APP+'ds2-help.en.txt')
        executable = archive.read(APP+'DS2Game')
        verify_fixed(executable)
        assert b'flightMode' in executable and b'[ios-vertex] invariant gl_Position enabled' in executable
    return data, {'bundleId': info['CFBundleIdentifier'], 'build': 23, 'uuid': report['uuid'],
                  'simulatorProfileAssertions': 19, 'phoneGameplayTested': False}


def guide(language, tag=RELEASE_TITLE):
    content = (DOCS / f'{tag.lower()}-guide.{language}.md').read_text(encoding='utf-8')
    body = markdown.markdown(content, extensions=['tables', 'fenced_code'])
    title = tag if language == 'zh-Hans' else f'DS2 {tag} Official Release'
    return f'''<!DOCTYPE html>
<html lang="{language}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>
:root{{color-scheme:dark;--background:#111a20;--text:#edf3f4;--muted:#b4c5cb;--line:#40535c;--accent:#8be0e0}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--background);color:var(--text);font:1rem/1.65 system-ui,sans-serif}}
main{{max-width:60rem;margin:auto;padding:clamp(1.15rem,4vw,3rem)}}h1{{font-size:clamp(2rem,5vw,3.5rem);line-height:1.15}}
h2{{border-top:1px solid var(--line);padding-top:1rem;margin-top:2rem}}h3{{color:var(--accent)}}a{{color:var(--accent)}}
table{{width:100%;border-collapse:collapse}}th,td{{text-align:left;vertical-align:top;padding:.65em;border-bottom:1px solid var(--line)}}
th{{color:var(--accent)}}code{{color:var(--accent);overflow-wrap:anywhere}}li{{margin-block:.3rem}}p{{overflow-wrap:break-word}}
</style></head><body><main>{body}</main></body></html>
'''.encode('utf-8')


def kit(platform, installer, data, guides):
    name = f'SomJs-DS2-{platform}-R0.85-Tester.zip'
    content = {installer: data, **guides}
    content['SHA256SUMS.txt'] = checksums(content)
    with ZipFile(DIST / name, 'w') as archive:
        for filename, value in content.items():
            archive.writestr(ZipInfo(filename), value, ZIP_STORED if filename == installer else ZIP_DEFLATED)
    with ZipFile(DIST / name) as archive:
        assert archive.testzip() is None and all(archive.read(key) == value for key, value in content.items())
    return name, (DIST / name).read_bytes()


def main():
    DIST.mkdir(parents=True, exist_ok=True)
    apk, android_record = android()
    ipa, ios_record = ios()
    guides = {f'DS2-R0.85-Guide.{language}.html': guide(language) for language in ('en', 'zh-Hans')}
    files = {ANDROID: apk, IOS: ipa, **guides}
    files.update((kit('Android', ANDROID, apk, guides), kit('iOS', IOS, ipa, guides)))
    for name, data in files.items():
        (DIST / name).write_bytes(data)
    (DIST / 'SHA256SUMS.txt').write_bytes(checksums(files))
    required = {ANDROID, IOS, 'DS2-R0.85-Guide.en.html', 'DS2-R0.85-Guide.zh-Hans.html',
                'SomJs-DS2-Android-R0.85-Tester.zip', 'SomJs-DS2-iOS-R0.85-Tester.zip'}
    assert required.issubset(files) and len(files) == 6
    summary = {'tag': 'R0.85', 'title': RELEASE_TITLE, 'version': '0.85', 'channel': 'stable',
               'android': android_record, 'ios': ios_record, 'files': {name: entry(data) for name, data in files.items()}}
    (DOCS / 'R0.85.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(f'Checked {len(files)} artifacts in {DIST}')


if __name__ == '__main__':
    main()
