"""Build a read-only audit of R32 phone logs and the reviewed screenshots.

Run r32_saves.py --check and r32_save_integrity.py first. No ADB access.
Use --final to reject incomplete evidence or missing reviews.
"""
import argparse
import csv
from datetime import datetime
import json
import re
from collections import Counter
from r32_saves import REPORT, sha

MANIFEST = 'a34891bc0e640219ff6979cde46d5490851d8d587dc0ca3fed0f4615c3211849'
APK = '0edcf44743dbf7b78e8c51539d9cd483748aaaf5b6ad1f5710a784043f9e3e28'
STATUS = {'scene':'进入场景', 'complete':'识别通关档', 'menu':'仅菜单识别',
          'crash':'异常退出', 'stuck':'未见场景', 'wrong':'进入错误场景', 'pending':'待核实'}

def read(path):
    return path.read_text(encoding='utf-8-sig', errors='replace') if path.is_file() else ''

def audit(row, review):
    name = row['case']
    state, image, note, *alt = review or ['pending','','']
    dirname = alt[0] if alt else name
    run = REPORT/'runs'/dirname
    tl = read(run/'timeline.txt')
    out = read(run/'return.txt')
    log = read(run/'ds2.log')
    lc = read(run/'logcat.txt')
    fname = row['filename']
    problems = []
    def require(check, reason):
        if not check:
            problems.append(reason)

    require(json.loads(read(run/'case.json') or '{}') == row, '清单')
    require('APK '+APK in tl, '安装包')
    for event in ['isolated', 'verified for cleanup']:
        require(any(all(x in line for x in (event+' /', fname, row['sha256'], str(row['mtime']), str(row['size'])))
                    for line in tl.splitlines()), event)
    require('removed verified temporary copy; empty' in tl, '临时副本清理')
    require(all(s in out for s in ['BlackActivity','isKeyguardShowing=false','mWakefulness=Awake','no-game-pid']), '归还状态')
    require('mounting ' in log and '/Addons over ' in log and 'Severed episode registered, total=2' in log, '剧情入口')
    require(all('/Addons/DS2DAT'+n+'.DAT' in log for n in '023'), '补丁包')
    require('Marker Patch' in lc, 'Marker 配置')
    require('ds_slot_*.deadspace2saved): 1 matches' in log, '目录枚举')
    opens = [(i, f) for i, line in enumerate(log.splitlines(),1)
             for f in re.findall(r'\\(ds_slot_\d+\.deadspace2saved)\) -> ',line)]
    require({f for _, f in opens} == {fname}, '打开对应槽')
    selected = re.search(r'slot opens before selection (\d+)',tl)
    confirm = 'read confirmed; inputs disabled'
    if state == 'scene':
        require(selected and len(opens)>int(selected[1]), '选档后重新打开')
        require(confirm in tl, '读档确认')
        require(row['chapter'] != 0, '通关档不应启动新流程')
    if confirm in tl:
        require(' menu ' not in tl.split(confirm,1)[1], '确认后有按键')
    if state == 'complete':
        require(row['chapter']==0 and row['round']==2, '通关档类型')
        require('frame ngmenu ' in tl and confirm not in tl and
                'menu ENTER' not in tl.split('frame ngmenu ',1)[-1], '通关菜单后确认')
    if state in ('complete','scene') and image:
        require('frame '+image.removesuffix('.jpg')+' ' in tl, '取图记录')
    if state in ('complete','scene'):
        require(not (run/'exception.txt').is_file(), '脚本异常')
        require('Fatal signal ' not in lc and 'FATAL EXCEPTION:' not in lc, '崩溃记录')
    require(image and (run/image).is_file() and (run/image).stat().st_size > 0, '画面')
    elapsed = ''
    if image and state=='scene':
        stamps = [next((line.split(' ',1)[0] for line in tl.splitlines() if token in line), '')
                  for token in (confirm, 'frame '+image.removesuffix('.jpg')+' ')]
        if all(stamps):
            elapsed = round((datetime.fromisoformat(stamps[1])-datetime.fromisoformat(stamps[0])).total_seconds(),1)
            require(elapsed>0, '截图时间')
        else:
            require(False, '缺少读档或截图时间')
    if problems and review:
        print(name, ', '.join(problems))
    state = state if not problems else 'pending'
    return dict(case=name, campaign='主线' if row['kind']=='main' else 'Severed',title=row['title'],
                played=row['played'], round=row['round'], date=row['date'], status=STATUS[state],
                detail=note, capture_seconds=elapsed, folder=dirname, frame=image, log_lines=','.join(str(i) for i,_ in opens),
                issues=','.join(problems), filename=fname, sha256=row['sha256'])

def write_report(rows):
    count=Counter(r['status'] for r in rows)
    print(' / '.join(f'{label} {n}' for label,n in count.items()))
    with (REPORT/'read-results.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    lines=['# 安卓 R32 存档读取实测','',
           '2026 年 12 月 15 日，PJE110，Android 15，0.2.12-internal (14)。使用手机现有的 game 和 Addons，保留 Severed 和 Marker Patch 配置。','',
           '[24 份截图总览](device-gallery.html) · [设备归还记录](device-final.txt) · [测试后原档复核](source-recheck.txt)','',
           '## 结果','']
    for campaign in ('主线','Severed'):
        group=[r for r in rows if r['campaign']==campaign]
        c=Counter(r['status'] for r in group)
        prefix = '主线存档' if campaign=='主线' else 'Severed 存档'
        lines.append(f"- {prefix}共 {len(group)} 份，"+'，'.join(f'{k} {v} 份' for k,v in c.items())+'。')
    times=[r['capture_seconds'] for r in rows if r['status']==STATUS['scene'] and r['capture_seconds']]
    if times:
        lines.extend(['',f'从确认读档到保存所选场景截图为 {min(times):.1f} 至 {max(times):.1f} 秒。该时间包含采样等待和截图传输，不能当作精确加载耗时。'])
    if not count[STATUS['pending']]:
        lines+=['','24 份存档的 96 项内部校验均通过。实测每次只放一个临时副本，退出后核对哈希和时间，再移除该副本。每次结束均确认存档目录为空、游戏进程已退出、OLED 黑屏页在前台且手机未锁。']
    lines+=['','主线 13 和 17 号是已通关存档，单独检查游戏识别情况，不开始新周目。其他档仅检查能否进入场景，确认读取后不再输入。没有测试后续游玩、写档或多档共存。部分场景偏暗，主线 09 号右上方的墙屏有雪花画面。仅凭截图无法判定渲染是否正常。','',
            '## 逐档证据','',
            '| 档号 | 原始进度 | 游戏时长 | 判定 | 观察 | 证据 |',
            '|---|---|---|---|---|---|']
    for r in rows:
        case=r['case']
        d='runs/'+r['folder']+'/'
        refs=''
        if not r['issues']:
            refs=f"[画面]({d}{r['frame']}) · [打开记录]({d}ds2.log) · [操作]({d}timeline.txt) · [归还]({d}return.txt)"
        lines.append(f"| {case} | {r['title']} | {r['played']} | {r['status']} | {r['detail']} | {refs} |")
    lines+=['','## 未计入读档判定的尝试','',
            '- [主线 02 首传](runs/main-02-transfer/timeline.txt)中断，重新校验完整文件后才启动游戏。',
            '- [DLC 02 首次定位菜单](runs/dlc-02-menu/timeline.txt)时文字还在移动，未确认读取，重新定位后实测。',
            '- [主线 18 首次启动](runs/main-18-touch/timeline.txt)时检测到触控，暂停操作。复核仍停在[标题页](runs/main-18-touch/idle.jpg)，未打开存档，已清理未变的临时副本并[恢复未锁黑屏](runs/main-18-touch/handoff-return.txt)。',
            '','## 样本与检查方法','',
            '主线采用 2026 年 6 月前备份中的 20 个槽位，Severed 采用 2026 年 11 月的 4 个槽位，剧情标识为 `pdlc1_ch01_mng`。第二章也使用这个标识，章节另从进度栏读取。剧情标识来自存档内容，手机日志记录了 Severed 注册和目标槽打开，未直接输出加载后的世界标识。同名主线和 DLC 存档分别测试。','',
            '交叉核对原始清单、手机文件尺寸、修改时间、SHA-256、补丁包、剧情注册、游戏打开的槽位和截图。常规档从单人游戏的“继续”进入。通过条件为菜单扫描后再次打开目标档，且截图能看到实际场景。通关档要求单独枚举、打开正确槽位，并看到“新游戏+”选项及通关档说明。','',
            '[样本清单](cases.csv) · [四项内部校验](integrity.csv) · [逐档结果与日志行号](read-results.csv) · [设备实测时间表](device-results.csv) · [设备预检](device-preflight/RESULT.md)','']
    (REPORT/'READ-REPORT.md').write_text('\n'.join(lines),encoding='utf8')

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--final',action='store_true')
    args=ap.parse_args()
    data=(REPORT/'cases.json').read_bytes()
    if sha(data)!=MANIFEST:
        raise SystemExit('Manifest changed')
    samples=json.loads(data)
    reviews=json.loads(read(REPORT/'frame-checks.json'))
    with (REPORT/'integrity.csv').open(encoding='utf-8-sig') as file:
        check={r['case']:r['matches'] for r in csv.DictReader(file)}
    if check!={x['case']:'4' for x in samples} or not reviews.keys()<=check.keys():
        raise SystemExit('Integrity check failed or unexpected case')
    rows=[audit(item,reviews.get(item['case'])) for item in samples]
    if args.final and any(x['issues'] or x['status']==STATUS['pending'] for x in rows):
        raise SystemExit('Incomplete review')
    write_report(rows)
if __name__=='__main__':
    main()
