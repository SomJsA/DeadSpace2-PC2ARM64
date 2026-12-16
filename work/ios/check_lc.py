"""Offline summary of one physical LiveContainer startup. Accept no stale host markers."""
import argparse
from pathlib import Path
import re


def inspect(data):
    matches = list(re.finditer(r'(?m)^\[ios\] DS2 I1 launch (\d+) arm64 AOT', data))
    if not matches:
        raise ValueError('Missing launcher timestamp')
    latest = matches[-1]
    run = data[latest.start():]
    out = {'start': int(latest.group(1))}
    for name, token in [
        ('shared', '[data] LC shared folder=1 selected=1'),
        ('request', '[data] one-shot test accepted'),
        ('packs', '[ios] game checked severed=1 icons=1 marker=1'),
        ('audio', '[DSaudio] event=guest-start configured=1 categoryError=-/0 activated=1'),
        ('output', '[DSaudio] event=output-ready'),
        ('present', '[display] first present'),
    ]:
        out[name] = token in run
    out['last_present'] = max([int(v) for v in re.findall(r'\[display\] present=(\d+)', run)] or [int(out['present'])])
    m = re.findall(r'\[DSaudio\] consumed=(\d+) nonSilent=(\d+) short=(\d+) droppedFrames=(\d+) queued=(\d+) error=(-?\d+)', run)
    if m:
        out.update(zip(('callbacks','nonSilent','short','droppedFrames','queued','audioError'),map(int,m[-1])))
    out['drawable'] = re.findall(r'\[display\] frame=(\d+) centerRGBMax=(\d+) gl=([0-9a-fA-F]+)',run)
    out['stop'] = re.findall(r'\[ios\] stopped code=(-?\d+)', run)
    out['auto_to_first_frame'] = all(out[x] for x in ['shared','request','packs','present'])
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log',type=Path)
    parser.add_argument('--since',type=int,default=0,help='earliest accepted device launch, UNIX seconds')
    args = parser.parse_args()
    info = inspect(args.log.read_text(encoding='utf-8',errors='replace'))
    if info['start'] < args.since:
        raise SystemExit('Stale host log')
    for field, value in info.items():
        print(field,value)
    if not info['auto_to_first_frame']:
        raise SystemExit(1)
