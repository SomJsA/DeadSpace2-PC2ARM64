"""Create the private Android save manager kit, with guides and the matching two defaults."""
import hashlib, json, re, sys, zipfile
from build48 import R, P, v, BASE, OUT, VERSION, CODE, PIN, read
from build47 import PRESETS
import deliver46 as kit

EXTRA = """
存档管理
────────
• 先在存档站保存，退出游戏，再从启动器首页打开「存档管理」。点一张卡片可以看战役、章节、难度、游玩时间、周目、检查点和文件修改时间。通关档可能只能用于新游戏＋。
• 点「编辑备注」写下位置或下一步计划，最多 240 字。备注留在本机，与当前存档内容关联。游戏覆盖该槽后，新进度不会沿用旧备注。要保留旧进度和备注，请先导出含备注 ZIP。
• 导出给电脑或其他兼容版本时点「导出原档」。要连同备注一起带走，点「导出含备注 ZIP」。将文件保存到下载目录等可访问的位置，卸载前请另存到应用目录以外。
• 点「导入存档」，选择单个 .deadspace2saved 原档或本页导出的单档 ZIP。按提示选择 01 至 20 号槽位，核对章节和时间后再确认。导入只处理进度文件，Severed 仍需对应 DLC 数据。不能用游戏安装包或日志 ZIP 代替。
• 例如从 15 号档复制到 02 号，点 15 号卡片 →「复制到其他槽位」→ 02 →「确认复制」。原槽保留。游戏会看到两份进度，请在「载入游戏」中核对章节和时间。
• 优先选空槽。覆盖已有存档需要再次确认。启动器每槽只保留最近一次被替换的不同进度，可从该槽的「恢复上份备份」取回。游戏内保存、卸载和清除数据不受此保护。重要进度请另存一份。
• 遇到校验失败，请保留来源文件，重新导出。请勿只在电脑上改文件名来换槽。
"""
def bundle_android(label,BASE,OUT,VERSION,CODE,PIN,previous,oldcode,version_dir,extra,insert):
    assert re.fullmatch('[a-z0-9]+',label)
    path=OUT/label
    m=json.loads(read(path/'package.json'))
    before=json.loads(read(BASE/'package.json'))
    assert before['sha256']==PIN and (m['version'],m['code'])==(VERSION,CODE)
    apk=path/m['apk']
    assert m['sha256']==v.sha(apk) and m['signer']==v.verify(apk)==before['signer']
    kit.E=R/'evidence'/version_dir/'host'
    assert m['sha256'] in read(kit.E/(label+'-host.txt'))
    files={}
    with zipfile.ZipFile(apk) as z:
        assert z.testzip() is None
        for k in PRESETS:
            name='controls/'+k+'.json'
            files[name]=z.read('assets/'+name)
            assert hashlib.sha256(files[name]).hexdigest()==m['entries']['assets/'+name]
    ver=VERSION.split('-')[0]
    stem='DS2-Android-'+ver
    box=kit.OUTBOX
    bundle=box/(stem+'-Tester.zip')
    note=box/(stem+'-Readme.txt')
    crash=box/(stem+'-Crash.txt')
    assert not any(t.exists() for t in (bundle,note,crash,box/apk.name))

    def update(kind):
        body=read(box/f'DS2-Android-{previous}-{kind}.txt').lstrip('\ufeff')
        text=(body.replace(previous,ver).replace(f'internal（{oldcode}）',f'internal（{CODE}）')
                  .replace(format(before['bytes'],','),format(m['bytes'],',')).replace(PIN,m['sha256']))
        assert f'（{oldcode}）' not in text and previous not in text
        return text
    guide=update('Readme').replace(insert,extra+'\n'+insert,1)
    assert m['sha256'] in guide and extra in guide and format(m['bytes'],',') in guide
    kit.write_once(note,guide)
    kit.write_once(crash,update('Crash'))
    target=kit.copy_once(apk)
    with zipfile.ZipFile(bundle,'x') as z:
        sums=[]
        for p in (target,note,crash):
            z.write(p,p.name)
            sums.append(f'{v.sha(p)}  {p.name}\n')
        for name,data in files.items():
            z.writestr(name,data)
            sums.append(f'{hashlib.sha256(data).hexdigest()}  {name}\n')
        z.writestr('SHA256SUMS.txt',''.join(sums))
    with zipfile.ZipFile(bundle) as z:
        assert z.testzip() is None and len(z.infolist())==6
        for entry in z.read('SHA256SUMS.txt').decode().splitlines():
            digest,name=entry.split('  ')
            assert hashlib.sha256(z.read(name)).hexdigest()==digest
    kit.register('kit-'+label,[target,note,crash,bundle])

def android(label):
    bundle_android(label,BASE,OUT,VERSION,CODE,PIN,'0.2.26',28,'dev-048',EXTRA,'存档检查')

if __name__=='__main__':
    android(sys.argv[1])
