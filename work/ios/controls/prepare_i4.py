"""Recreate the I4 iOS delta from the verified I3 delta."""
from pathlib import Path
import plistlib,shutil
R=Path(__file__).resolve().parents[2]
base=R/"work/build/dev-046/i3a/delta"
out=R/"work/build/dev-046/i4/delta"
if out.exists(): shutil.rmtree(out)
shutil.copytree(base,out)
shutil.copy2(R/"work/ios/ios_screen.m",out/"ios/ios_screen.m")
shutil.copy2(Path(__file__).with_name("ds2_swipe_fixed.h"),out/"ios/host/ds2_swipe.h")
p=out/"ios/Info.plist"; info=plistlib.loads(p.read_bytes()); info.update(CFBundleShortVersionString="0.2.25",CFBundleVersion="5"); p.write_bytes(plistlib.dumps(info))
b=out/"ios/build_ipa.py"; s=b.read_text(encoding="utf8").replace("0.2.24-I3","0.2.25-I4").replace("DS2-iOS-I3","DS2-iOS-I4").replace("'-I3'","'-I4'"); b.write_text(s,encoding="utf8",newline="\n")
for n in ("ios/ios_main.m","ios/DS2Preferences.m"):
 p=out/n; s=p.read_text(encoding="utf8").replace("0.2.24 · I3","0.2.25 · I4").replace("0.2.24","0.2.25").replace("I3","I4"); p.write_text(s,encoding="utf8",newline="\n")
print(out)
