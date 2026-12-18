"""Build local-only tester deliveries. No resource pack, save, or raw report travels in either kit."""
from pathlib import Path
import hashlib, json, plistlib, shutil, sys, zipfile, uuid, struct
from build46 import R, P, BASE, OUT, VERSION, CODE, PIN, PRESETS, v, read, emit
OUTBOX=R/'deliverables'
E=R/'evidence/dev-046/host'
def write_once(target,text):
    with target.open('xb') as w:
        w.write(text.encode('utf-8-sig'))
def copy_once(origin):
    target=OUTBOX/origin.name
    with origin.open('rb') as f, target.open('xb') as g:
        shutil.copyfileobj(f,g)
    assert v.sha(origin)==v.sha(target)
    return target
def register(key,files):
    sums={p.name:v.sha(p) for p in files}
    registry=OUTBOX/'SHA256SUMS.txt'
    old=registry.read_bytes()
    assert all(name.encode() not in old for name in sums)
    with registry.open('ab') as w:
        if not old.endswith(b'\n'):w.write(b'\n')
        for name,h in sums.items():w.write(f'{h}  {name}\n'.encode())
    emit(E/(key+'.json'),json.dumps(sums,indent=2))
    print(json.dumps(sums,indent=2))
def macho(data):
    assert data[:4]==b'\xcf\xfa\xed\xfe'
    pos=32
    for _ in range(struct.unpack_from('<I',data,16)[0]):
        code,length=struct.unpack_from('<II',data,pos)
        if code==27:return str(uuid.UUID(bytes=data[pos+8:pos+24])).upper()
        pos+=length
    raise ValueError('missing Mach-O UUID')
def apple(label):
    base=OUT/label/'mac-out'
    ipa=next(base.glob('*.ipa'))
    symbols=next(base.glob('*-symbols.zip'))
    ver=VERSION.split('-')[0]
    note=OUTBOX/f'DS2-iOS-{ver}-I3-LC-Readme.txt'
    assert not any(t.exists() for t in (OUTBOX/ipa.name,note))
    with zipfile.ZipFile(ipa) as z,zipfile.ZipFile(symbols) as s:
        assert z.testzip()==s.testzip()==None
        app='Payload/DS2Game.app/'
        info=plistlib.loads(z.read(app+'Info.plist'))
        assert (info['CFBundleIdentifier'],info['CFBundleShortVersionString'],info['CFBundleVersion'])==('io.github.ds2port.ios.lc',ver,'4')
        game=z.read(app+'DS2Game')
        debug=s.read(max(s.infolist(),key=lambda f:f.file_size))
        assert b'GameController.framework' in game and b'_ds2_physical' in debug and b'probe46' not in game
        ident=macho(game)
        assert ident==macho(debug)
        objects=(base/'objects.txt').read_text().splitlines()
        assert len(set(objects))==len(objects)==806 and objects==(R/'work/build/r34/i2b/mac-out/objects.txt').read_text().splitlines()
    target=copy_once(ipa)
    write_once(note,f"""死亡空间 2  /  iOS LiveContainer {ver}（4）

这是给现有 LiveContainer 版使用的内部测试包。数据另备，不需要 JIT。更新已有版本时，选择原来的 io.github.ds2port.ios.lc.app 项以保留数据关联。首次导入时请使用自己的游戏数据。

先在系统中连接支持扩展布局的手柄。游戏设置里的「纯手柄」始终隐藏按键。原触控模式也能接手柄，操作手柄会隐藏虚拟按键，断开后恢复。
按键隐藏时，双指在画面内按住 1.2 秒，可以继续游戏、本局改用触屏或结束本局。结束会丢失未保存的进度。返回启动器后，下一局需要重新打开应用。
本版沿用 iOS 的触控设置，安卓的两套 JSON 不适用于 iOS。模拟器验证使用合成输入，具体手柄型号还需实测。
SHA-256  {v.sha(ipa)}
""")
    register('ios-'+label,[target,note])
    print('symbol UUID',ident,'symbols SHA-256',v.sha(symbols))
def android(label):
    base=OUT/label
    m=json.loads(read(base/'package.json'))
    before=json.loads(read(BASE/'package.json'))
    apk=base/m['apk']
    assert before['sha256']==PIN and m['version']==VERSION and m['code']==CODE
    assert m['sha256']==v.sha(apk) and m['signer']==v.verify(apk)==before['signer']
    channels={'controls/'+k+'.json':(P/(k+'.json')).read_bytes() for k in PRESETS}
    with zipfile.ZipFile(apk) as z:
        assert z.testzip()==None
        assert all(z.read('assets/'+k)==value for k,value in channels.items())
    ver=VERSION.split('-')[0]
    stem='DS2-Android-'+ver
    bundle=OUTBOX/(stem+'-Tester.zip')
    note=OUTBOX/(stem+'-Readme.txt')
    crash=OUTBOX/(stem+'-Crash.txt')
    assert not any(t.exists() for t in (bundle,note,crash,OUTBOX/apk.name))
    def update(t):
        return (read(OUTBOX/f'DS2-Android-0.2.23-{t}.txt').lstrip('\ufeff')
            .replace('0.2.23',ver).replace('internal（25）',f'internal（{CODE}）')
            .replace('43,119,544',format(m['bytes'],',')).replace(PIN,m['sha256']))
    guide=update('Readme')
    assert m['sha256'] in guide and format(m['bytes'],',') in guide
    extra="""手柄和触控
──────────
在「游戏设置」里选择操作方式，再点右上角「保存」。更改下次启动生效。

• SomJs小巧思适合双指。右侧空白处点一下举枪，再点开火，按住连射。
• DV机的小巧思适合三指。瞄准后用左上键开火，右手拖动转向。右侧空白处轻点使用念力，最右侧六分之一区域轻点退瞄或放下物体。
• 在对应方案的「编辑按键」里可以拖动按钮、更改大小和触发范围。「偏好」里可调整手势、瞄准速度和震动。先在编辑器保存配置，再在游戏设置保存操作方式。两个方案分开保存。
• 解压后的 controls/somjs.json 和 controls/dv.json 是内置默认范例，可以直接使用内置方案。交换配置时在「偏好」中导入同一方案的 JSON，检查预览后点保存。导出会写出当前编辑内容。
• 在系统里连接手柄。触控方案下，手柄有输入时隐藏虚拟按键，断开连接后恢复。「纯手柄」完全隐藏按键，即使未连接手柄也不显示。各型号的按键和轴映射还需实测。
• 游戏中按一次系统返回会提示，2 秒内再返回一次就会结束本局并回到启动器。未保存的进度会丢失。手柄 B 键用于游戏内取消。
"""
    guide=guide.replace('闪退后按时间导出',extra+'\n闪退后按时间导出',1)
    diag='本版还会保留本次游戏最近几次内存、前后台状态和电池温度采样，以及能记录到的退出原因。突然终止时可能没有最后一条。双返回结束本局时，若记录齐全会显示「返回启动器」。若在低电预检时退出，可能只看到「系统异常退出」且没有游戏日志。请同时说明当时是否看到电量提示。'
    guide=guide.replace('• 本版用于定位','• '+diag+'\n• 本版用于定位')
    write_once(note,guide)
    write_once(crash,update('Crash').rstrip()+'\n• '+diag+'\n')
    target=copy_once(apk)
    with zipfile.ZipFile(bundle,'x') as z:
        for path in (target,note,crash):z.write(path,path.name)
        for name,val in channels.items():z.writestr(name,val)
        sums=''.join(f'{v.sha(p)}  {p.name}\n' for p in (target,note,crash))
        sums+=''.join(f'{hashlib.sha256(b).hexdigest()}  {name}\n'for name,b in channels.items())
        z.writestr('SHA256SUMS.txt',sums)
    with zipfile.ZipFile(bundle) as z:
        assert z.testzip()==None and len(z.infolist())==6
        for line in z.read('SHA256SUMS.txt').decode().splitlines():
            digest,name=line.split('  ')
            assert hashlib.sha256(z.read(name)).hexdigest()==digest
    register('kit-'+label,[target,note,crash,bundle])
if __name__=='__main__':
    {'android':android,'ios':apple}[sys.argv[1]](sys.argv[2])
