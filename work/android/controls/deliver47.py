"""Create the private Android controls kit, with guides and the matching two defaults."""
import hashlib, json, re, sys, zipfile
from build47 import R, P, v, BASE, OUT, VERSION, CODE, PIN, PRESETS, read
import deliver46 as kit

EXTRA = """
情景按键和手势
─────────────
• 背包、商店和工作台可以直接点物品或节点，再用左下十字键微调。只显示当前可用方向的箭头。松手时按所指方向移动一次，松手前滑回中心可取消。十字键中心不会确认。
• 背包里轻点物品格，再点「操作」。高亮的命令会显示在右下角，点「取消」返回。空格没有物品操作。请看清「使用」与「扔下」再点。
• 在左上方选「商店」「物品栏」或「保险箱」。单击商品查看，连续点同一件两次申请购买。物品栏点「操作」，上下切换「出售」和「移动」，点「取消」返回。弹出确认窗口时再选确认或取消。长列表上下拖动，左右拖动翻页。
• 工作台点装备后选「查看」。点节点只移动高亮。已占用、未接通或缺节点时会显示原因。点「升级 −1」会申请花一个节点，请确认选对了位置。识别不到的页面按游戏提示操作。
• 轻点交互键不会展开说明。按住约三分之一秒可查看手势，向一个方向滑动后再滑回中心可取消。在「编辑按键」里点交互键，打开「交互键手势」，可分别修改轻点、上下左右滑动和长按松开。比如选择「下滑」再选「换弹」。换弹时不会自动举枪。
• 在编辑器中点左上角近战键可调整「顶部留白」，默认紧凑。如容易碰到系统边缘，改回标准。两种设置都会避开挖孔和系统保留区域。
• 在「编辑按键 → 偏好」里设置「持物时轻点右屏」。SomJs 默认投射，DV 默认尝试收取。抓取与下一次操作需要两次独立轻点。SomJs 可用念力键解除，DV 默认轻点右缘放下物体。
• 反馈按键问题时请注明方案、页面、选中的物品或节点、操作手势和实际结果。如有自定义手势，也请说明。
"""

def android(label):
    assert re.fullmatch('[a-z0-9]+',label)
    path=OUT/label
    m=json.loads(read(path/'package.json'))
    before=json.loads(read(BASE/'package.json'))
    assert before['sha256']==PIN and (m['version'],m['code'])==(VERSION,CODE)
    apk=path/m['apk']
    assert m['sha256']==v.sha(apk) and m['signer']==v.verify(apk)==before['signer']
    assert not json.loads(read(path/'native/proof.json'))['probe']
    kit.E=R/'evidence/dev-047/host'
    assert m['sha256'] in read(kit.E/(label+'-host.txt'))
    for suffix in ['-native.txt','-profiles.txt']:
        assert read(kit.E/(label+suffix)).startswith('PASS')
    files={}
    with zipfile.ZipFile(apk) as z:
        assert z.testzip() is None
        for k in PRESETS:
            name='controls/'+k+'.json'
            files[name]=z.read('assets/'+name)
            assert files[name]==(P/(k+'.json')).read_bytes()
    ver=VERSION.split('-')[0]
    stem='DS2-Android-'+ver
    box=kit.OUTBOX
    bundle=box/(stem+'-Tester.zip')
    note=box/(stem+'-Readme.txt')
    crash=box/(stem+'-Crash.txt')
    assert not any(t.exists() for t in (bundle,note,crash,box/apk.name))

    def update(kind):
        body=read(box/f'DS2-Android-0.2.24-{kind}.txt').lstrip('\ufeff')
        text=(body.replace('0.2.24',ver).replace('internal（26）',f'internal（{CODE}）')
                  .replace(format(before['bytes'],','),format(m['bytes'],',')).replace(PIN,m['sha256']))
        assert '（26）' not in text and '0.2.24' not in text
        return text
    guide=update('Readme').replace('闪退后按时间导出',EXTRA+'\n闪退后按时间导出',1)
    assert m['sha256'] in guide and EXTRA in guide and format(m['bytes'],',') in guide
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

if __name__=='__main__':
    android(sys.argv[1])
