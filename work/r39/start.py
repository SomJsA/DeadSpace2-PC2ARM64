from pathlib import Path
import shutil
r=Path(__file__).parent
old=r.parent/'r38'
for n in ('settings.py','port.py','pack.py','LauncherSettings.java','integrate.py','profile.inc','post.inc','scale.inc','extract.py','shaders.py','SMAA-license.txt','RefreshMatch.java','RefreshPlan.java'):
 t=(old/n).read_text(encoding='utf8')
 if n=='settings.py':t=t.replace('/r38\'','/r39\'')
 if n=='pack.py':
  t=t.replace('0.2.16','0.2.17').replace('0.2.15','0.2.16').replace('17 if trial else 18','18 if trial else 19').replace('stays at 17','stays at 18')
 if n=='port.py':
  t=t.replace('    return files,extra','    import mobile\n    mobile.install(files,extra,G,H)\n    return files,extra')
 if n=='LauncherSettings.java':t=t.replace('0.2.16','0.2.17')
 assert not (r/n).exists()
 (r/n).write_text(t,encoding='utf8')
shutil.copytree(old/'assets',r/'assets')
