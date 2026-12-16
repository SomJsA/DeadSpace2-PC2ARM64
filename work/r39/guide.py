from pathlib import Path
p=Path(__file__).with_name('LauncherSettings.java')
s=p.read_text('utf8')
def once(a,b,n=1):
 global s
 assert s.count(a)==n,a
 s=s.replace(a,b)
if '"小巧思操作说明"' not in s:
 once('if(page==3||page==4){page=page==3?0:2;', 'if(page>=3){page=page==4?2:0;')
 once('"全部设置项","许可文本"}[page]', '"全部设置项","许可文本","小巧思操作说明"}[page]')
 once('(page==2||page==4)?', '(page==2||page>=4)?',2)
 once('            if(page==4){', '''            if(page==5){
                title("移动和视角");
                paragraph("左半屏轻推慢走，推远疾跑。右半屏滑动转动视角，轻点进入瞄准，再点一次触发主动作，按住可持续输入。点退瞄或疾跑可收起瞄准。念力抓住物体时，推远仍保持链接。");
                paragraph("从左上方的箭头区起手，上滑出拳，下滑踩踏。交互键用于开门、拾取和挣脱。");
                title("RIG 与指路");
                paragraph("轻点 RIG 展开快捷操作。游戏继续运行，点左上暂停才会暂停。点装备卡可切换，数字包括背包备用量。直接从 RIG 向屏内拖动可扇选，拖回中心取消。原地长按 RIG 后松开可在无重力区起降。");
                paragraph("轻点指路查看当前目标，按住向内拖选任务、储存点、工作台或商店。松开后会按游戏原有顺序切换，需要几秒。点结束指路提前收起。");
                title("瞄准和补给");
                paragraph("切换和副模式共用一个键。轻点枪上的弹药数字换弹。点念力尝试抓取，抓取后点解除可放下。点背部五边形施放静滞。能量空时点仪表会尝试使用库存中的能量包。轻点身体其他区域使用血包。");
                paragraph("自动定位会受到视角和光照影响。可在编辑按键位置中拖动静滞、弹药或补血触点。手动定位后位置固定，选择还原并保存可恢复默认。");
                title("背包和设施");
                paragraph("点背包打开物品栏。看清高亮框时可点格子移选，也可在面板上滑动一格，或用方向键。商店和工作台可滑动或点按面板方向移选。确认和返回单独操作。需要全套按键时，展开 RIG 点手柄，再点小巧思切回。");
            }else if(page==4){''')
 once('                    line(body,button("全部设置项  ›"', '''                    line(body,button("小巧思操作说明",()->{page=5;build();},false),8);
                    line(body,button("全部设置项  ›"''')
 p.write_text(s,encoding='utf8')
