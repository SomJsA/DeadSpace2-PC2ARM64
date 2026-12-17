"""Summarize local DS2 diagnostics without extracting files or printing raw private log text."""
import argparse, hashlib, json, re, subprocess, zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
SHA='4073bc386cbd77859eaed94ce3d13f53a79052b65b246f786c242cb9c343497c'
LIB=ROOT/'work/build/r43/sound1/native/libds2.so'
RUNS=('', 'previous/', 'older-2/', 'older-3/', 'older-4/', 'last-fault/')
EXPECTED={'report.txt','unavailable.txt'} | {p+n for p in RUNS for n in ('run.txt','ds2.log','ds2-crash.txt')}

def value(text, pat):
    m=re.search(pat,text,re.M)
    return m[1] if m else None

def summarize(file):
    if file.stat().st_size>32*1024**2:raise ValueError("archive too large")
    with zipfile.ZipFile(file) as z:
        names=z.namelist()
        if (not set(names)<=EXPECTED or 'report.txt' not in names or len(set(names))!=len(names)
                or sum(i.file_size for i in z.infolist())>28*1024**2
                or any(i.file_size>1024**2 and not i.filename.endswith('ds2.log') for i in z.infolist())):
            raise ValueError("not a supported report")
        def get(k):return z.read(k).decode('utf-8','replace')
        report=get('report.txt')
        exits=[]
        for line in report.splitlines():
            m=re.fullmatch(r'exitMs=(\d{1,16}) pid=(\d{1,9}) reason=([A-Z_]+)\(\d+\) status=(-?\d+) pssKiB=(\d+) rssKiB=(\d+)',line)
            if m:
                timestamp,pid,reason,status,pss,rss=m.groups()
                exits.append(dict(ms=int(timestamp),pid=int(pid),reason=reason,status=status,pssKiB=pss,rssKiB=rss,frames=[]))
            m=re.fullmatch(r'#\d+ libds2\.so rel_pc=(0x[0-9a-f]{1,16}) build=[0-9a-fA-F-]+',line)
            if m and exits and len(exits[-1]['frames'])<32:exits[-1]['frames'].append(m[1])
            if len(exits)>16:raise ValueError('unexpected history count')
        scope=value(report,r'^scope=(all|single|exit)\b') or 'legacy'
        source=value(report,r'^scope=single source=(previous|older-[234]|live|last-fault)\b')
        match=value(report,r'\bexitMatch=(none|pid-and-time|nearby-time-only)\b')
        if scope=='single' and (not source or len(exits)>1 or set(names)!={'report.txt','run.txt','ds2.log','ds2-crash.txt'}):
            raise ValueError('invalid single report')
        if scope=='exit' and (set(names)!={'report.txt'} or len(exits)!=1):
            raise ValueError('invalid exit-only report')
        runs={}
        for folder in RUNS:
            if folder+'run.txt' not in names:continue
            log=get(folder+'ds2.log')
            crash=get(folder+'ds2-crash.txt')
            info=get(folder+'run.txt')
            stamp=max(int(value(info,r'logModifiedMs=(\d{1,16})') or 0),
                      int(value(info,r'crashModifiedMs=(\d{1,16})') or 0))
            start=int(value(info,r'startMs=(\d{1,16})') or 0)
            build=value(info,r'^launch=(\d+\.\d+\.\d+(?:-internal)? \(\d+\))') or 'unknown'
            pid=int(value(info,r' pid=(\d{1,9})') or 0)
            metrics=re.findall(r'^\[gl\] frame (\d+): ([0-9.]+) fps',log,re.M)
            result=dict(pid=pid,gameBuild=build,startMs=start,modifiedMs=stamp,storedLogBytes=len(log.encode()),crashBytes=len(crash.encode()),
                        severedRegistered='Severed episode registered' in log,lastFrame=metrics[-1] if metrics else None,
                        signal=value(crash,r'^Native crash: (SIG[A-Z]{2,10})'),
                        guestFunction=value(crash,r'^Guest function: (0x[0-9a-fA-F]{1,16})'),
                        guestTrap=value(crash+'\n'+log,r'guest trap at ([0-9a-fA-F]{8})'),
                        exitCode=value(crash,r'^Game exited with code (\d+)'),
                        fatal='[void] FATAL:' in log,
                        nearExitMs=[x['ms'] for x in exits if stamp and x['ms']>=start and 0<=x['ms']-stamp<=(120000 if pid else 2000) and (not pid or x['pid']==pid)])
            runs[source or folder.rstrip('/') or 'latest']=result
        return dict(scope=scope,exitMatch=match,selectedMs=int(value(report,r'\bselectedMs=(\d{1,16})') or 0),
                    runs=runs,history=exits)

def symbols(report,tool):
    if hashlib.sha256(LIB.read_bytes()).hexdigest()!=SHA: raise ValueError('symbol image mismatch')
    for event in report['history']:
        if event['frames']:
            proc=subprocess.run([str(tool.resolve(strict=True)),'-C','-f','-e',str(LIB),*event['frames']],check=True,
                                capture_output=True,text=True,timeout=20)
            event['symbols_if_matching_build']=proc.stdout.splitlines()

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('zip',type=Path)
    cli.add_argument('--addr2line',type=Path,help='Only for independently confirmed game library 4073bc38... (0.2.20-23).')
    arg=cli.parse_args()
    obj=summarize(arg.zip)
    if arg.addr2line:symbols(obj,arg.addr2line)
    print(json.dumps(obj,indent=2))
