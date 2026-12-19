"""Release dev-049 with the two checked RIG preferences, current guides and no user data."""
import sys
from build49 import R,BASE,OUT,VERSION,CODE,PIN
from deliver48 import bundle_android

GUIDE="""
长按 RIG 指路
────────────
• 在普通游玩画面按住右上角 RIG 约半秒，出现「指路」时已经开始导航。按住可持续显示，松手后约 4 秒结束。轻点上方「结束指路」可以提前关闭。其他操作或打开面板也可能关闭路线。
• 轻点 RIG 仍可展开或收起。想换枪时直接从 RIG 向内拖动，不要先停住长按。切换路线目的地请从「指路」键向内拖动。
• 开关位置在「游戏设置」→ 选择 SomJs 或 DV →「编辑按键」→「偏好」→「长按 RIG 指路」。点选后在编辑器保存。两套方案分别记忆，默认开启，旧配置缺少此项时也开启。可单独设置是否显示「独立指路键」。
• 开启时，无重力区先轻点 RIG 展开，再按住「收起」，看到「起降」后松手。关闭后直接长按 RIG 松手可用原有起降操作。是否能起降由游戏判定。
"""
if __name__=='__main__':
    label=sys.argv[1]
    host=R/'evidence/dev-049/host'
    assert 'PASS 82 RIG checks' in (host/(label+'-host.txt')).read_text(encoding='utf8')
    assert (host/(label+'-profiles.txt')).read_text(encoding='utf8').startswith('PASS 43 profile checks')
    bundle_android(label,BASE,OUT,VERSION,CODE,PIN,'0.2.27',29,'dev-049',GUIDE,'情景按键和手势')
