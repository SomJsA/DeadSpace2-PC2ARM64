"""Make the local tester kit. Never include game assets, evidence or signing material."""
from pathlib import Path
import hashlib, json, sys, zipfile, shutil
from build45 import OUT, R, CODE, VERSION, PIN, v, read, emit

def deliver(label):
    src=OUT/label
    out=R/'deliverables'
    meta=json.loads(read(src/'package.json'))
    apk=src/meta['apk']
    assert meta['version']==VERSION and meta['code']==CODE and meta['sha256']==v.sha(apk)
    assert meta['signer']==v.verify(apk)
    prev=json.loads(read(R/'work/build/r44/final/package.json'))
    assert prev['sha256']==PIN and prev['signer']==meta['signer']
    assert set(meta['entries'])==set(prev['entries'])
    assert {k for k in meta['entries'] if meta['entries'][k]!=prev['entries'][k]}=={'classes.dex','AndroidManifest.xml'}
    suffix=VERSION.split('-')[0]
    stem='DS2-Android-'+suffix
    bundle=out/(stem+'-Tester.zip')
    helpfile=out/(stem+'-Readme.txt')
    notice=out/(stem+'-Crash.txt')
    assert all(not path.exists() for path in (out/apk.name,bundle,helpfile,notice))
    guide=read(out/'DS2-Android-0.2.21-Readme.txt')
    guide=guide.lstrip('\ufeff').replace('0.2.21',suffix).replace('internal（23）',f'internal（{CODE}）')
    guide=guide.replace('43,107,256',format(meta['bytes'],',')).replace(PIN,meta['sha256'])
    guide=guide.replace('请直接覆盖安装并重新启动游戏。','请覆盖安装。已有闪退时先在启动器导出日志，之后再启动游戏。')
    insert='''闪退后按时间导出
────────────────
1. 刚闪退时请先别点「启动游戏」。直接覆盖安装本版，打开启动器即可。请勿卸载或清除应用数据。
2. 点「导出闪退日志」，按手机本地日期和时间选中那一次。通常选带有「异常」或与闪退时间最接近的游戏日志。已重新进过游戏时，查看「上一次」和「更早」。
3. 点「保存到下载」。看到保存成功后，去文件管理器的下载目录找刚生成的 DS2-log- 开头的 ZIP。文件名是导出时间。也可通过「另存为…」选择其他位置。
4. 核对后只把这次的 ZIP 私下发给邀请人，同时写上闪退时的游戏版本、时间和最后看到的画面，例如过场、黑屏加载或第二章场景。无需重打、录屏或附上存档。

怎样判断该选哪一条
──────────────────
• 「日志最后更新」可能比闪退略早。能取得启动和退出时间时，会在下一行补充。「相近退出」只表示时间接近，无法确定属于同一局。
• 若没有对应游戏日志，可选同一时刻的「系统异常退出」。旧版已覆盖的内容无法恢复。默认只导出选中的一条，需要多局对照时才选择「全部记录」。
• 更新后最多保留最近 5 次有内容的运行，另保留最近一次被游戏记录的异常。较大的日志只保留开头和末尾。系统记录可能缺失，空的错误文件也可以保留。
• 文件含机型、版本、时间、部分设置、游戏路径和运行记录。应用会过滤网络行，不打包存档、游戏资源和完整内存转储，不会自动发送。
• 如果已用 0.2.22 导出过，旧 ZIP 可能含局域网地址和主机名，请留在本机，用本版重新导出。无需访问 Android/data 或开启 Wi-Fi 导入。
• 本版用于定位 Severed 第一章转第二章闪退，切章问题仍在调查。
'''
    guide=guide.replace('从旧版更新\n',insert+'\n从旧版更新\n',1)
    guide=guide.replace('已在一加 PJE110 上验证启动，其他机型欢迎反馈。','机型、系统版本和闪退发生的具体时间有助于排查。')
    assert '选择' in guide and '日志最后更新' in guide and '保存到下载' in guide and meta['sha256'] in guide and '0.2.21' not in guide
    assert meta['apk'] in guide and f'internal（{CODE}）' in guide and format(meta['bytes'],',') in guide
    def write(file,text):
        file.write_bytes(text.replace('\r\n','\n').replace('\n','\r\n').encode('utf-8-sig'))
    write(helpfile,guide)
    write(notice,f'死亡空间 2  /  安卓 {VERSION}（{CODE}）\n\n'+insert)
    shutil.copyfile(apk,out/apk.name)
    assert v.sha(out/apk.name)==meta['sha256']
    with zipfile.ZipFile(bundle,'x') as z:
        for path in (notice,helpfile,out/apk.name): z.write(path,path.name)
        z.writestr('SHA256SUMS.txt',''.join(f'{v.sha(p)}  {p.name}\n' for p in (notice,helpfile,out/apk.name)))
    with zipfile.ZipFile(bundle) as z:
        assert z.testzip() is None and len(z.infolist())==4
        assert hashlib.sha256(z.read(apk.name)).hexdigest()==meta['sha256']
    registry=out/'SHA256SUMS.txt'
    previous=registry.read_bytes()
    assert all(f.name.encode() not in previous for f in (apk,bundle,helpfile,notice))
    with registry.open("ab") as f:
        if not previous.endswith(b'\n'): f.write(b'\n')
        for path in (out/apk.name,bundle,helpfile,notice):
            f.write(f'{v.sha(path)}  {path.name}\n'.encode())
    receipt={p.name:v.sha(p) for p in (out/apk.name,bundle,helpfile,notice)}
    emit(R/'evidence/dev-045/host'/('kit-'+label+'.json'),json.dumps(receipt,indent=2))
    print(json.dumps(receipt,indent=2))
if __name__=='__main__': deliver(sys.argv[1])
