"""Validate all real menu and node paths without replaying a game."""
from pathlib import Path
import subprocess,pathlib,sys,re
import pack
here=Path(__file__).resolve().parent
folder=pack.BUILD/'checks'/'station'
folder.mkdir(exist_ok=True,parents=True)
jdk=Path(pack.v.ENV['JAVA_HOME'])/'bin'
src=(pack.ROOT/'evidence/r40/device/p1b/tree.probe').read_text('utf8')
rows=[u.split() for u in src.splitlines() if u.startswith('[r40node]')]
assert len(rows)==18 and all(int(u[1])==i for i,u in enumerate(rows))
table={u[3]:int(u[1])+1 for u in rows}
assert len(table)==18
values=[]
for r in rows:
    values.extend([int(r[4],16),int(r[5],16),*[table.get(col,0) for col in r[10:14]]])
(folder/'tree.txt').write_text(','.join(map(str,values)),encoding='ascii')
subprocess.run([jdk/'javac.exe','-encoding','UTF-8','-d',folder,here/'SomStation.java',here/'TestStation.java',here/'TestDirect.java',here/'SomDirect.java'],check=True)
subprocess.run([jdk/'java.exe','-cp',folder,'io.github.ds2port.TestStation',folder/'tree.txt'],check=True)
subprocess.run([jdk/'java.exe','-cp',folder,'io.github.ds2port.TestDirect',folder/'tree.txt'],check=True)
