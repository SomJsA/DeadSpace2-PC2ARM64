package io.github.ds2port;

/** Menu policy shared by SomJs and DV. The renderer and hit test use the same row.
 * A null entry has neither a visible key nor an invisible touch target.
 * Index 0..3 = d-pad, 4/5 = B/A, 6..8 = page strip, 9/10 = generic X/Y. */
final class SomPanel {
    private static final int LR=9,UD=6,ALL=15;
    private static String[] row(int arrows,String back,String action,String left,String right,String last){
        return new String[]{(arrows&1)!=0?"←":null,(arrows&2)!=0?"↑":null,(arrows&4)!=0?"↓":null,
                (arrows&8)!=0?"→":null,back,action,left,right,last,null,null};
    }
    private static String[] dialog(String action){return row(0,"取消",action,null,null,null);}
    private static String[] store(int arrows,String action){return row(arrows,arrows==LR?"退出":"返回",action,"商店","物品栏","保险箱");}
    private static String[] bag(String action){return row(ALL,"返回",action,"上页","下页","关闭");}
    private static final String[] GENERIC={"←","↑","↓","→","返回","确认","上页","下页","关闭","X","Y"};
    private static final String[] JOURNAL=bag("选择"), EMPTY=bag(null), ITEM=bag("操作"), EQUIPPED=bag("武器");
    private static final String[] USE=row(UD,"取消","使用",null,null,null), DROP=row(UD,"取消","扔下",null,null,null);
    private static final String[] EQUIPMENT=row(UD,"取消","选择",null,null,null);
    private static final String[] LIST=row(UD,"退出","查看",null,null,null);
    private static String[] node(String action){return row(ALL,"返回",action,"上一件","下一件",null);}
    private static final String[] TREE=node("选节点"), SPENT=node("已占用"), LOCKED=node("未接通");
    private static final String[] POOR=node("缺节点"), READY=node("升级 −1");
    private static final String[] NOTE=dialog("知道了"), CONFIRM=dialog("确认");
    private static final String[] ENTRY=store(LR,"进入"), BUY=store(ALL,"购买"), PACK=store(ALL,"操作");
    private static final String[] SAFE=store(ALL,"取出"), NO_GOODS=store(0,null);
    private static final String[] OPTIONS=row(UD,"取消","选定",null,null,null);
    private static final String[] SELL=row(UD,"取消","出售",null,null,null);
    private static final String[] MOVE=row(UD,"取消","移动",null,null,null);
    private static final String[] EXIT=row(0,null,null,null,null,null);
    static String[] keys(int screen,int[] s){
        if(screen==1){
            switch(s[22]){
                case 0:case 1:return JOURNAL;
                case 3:return s[30]==0||s[23]==1?EMPTY:s[30]<0?EQUIPPED:ITEM;
                // A semiconductor and a med pack share a class. Only use the real action state.
                case 8:return s[30]>0?USE:EQUIPMENT;
                case 9:return s[30]>0?DROP:EQUIPMENT;
                default:return GENERIC;
            }
        }
        if(screen==2){
            if(s[32]==18)return NOTE;
            if(s[32]==28)return EXIT;
            if(SomStation.page(s)==SomStation.LIST)return LIST;
            if(SomStation.page(s)==SomStation.TREE){
                switch(s[37]){
                    case 1:return SPENT;
                    case 2:return LOCKED;
                    case 3:return POOR;
                    case 4:return s[38]>0?READY:POOR;
                    default:return TREE;
                }
            }
        }
        if(screen==3){
            switch(s[32]){
                case 51:if(SomStation.page(s)==51)return ENTRY;break;
                case 8:
                    if(SomStation.page(s)==8)return s[33]==0?BUY:s[33]==1?PACK:SAFE;
                    if(s[39]==1&&s[40]==0&&s[33]>=0&&s[33]<3)return NO_GOODS;
                    break;
                // The highlighted command has its own state, even though the popup stays open.
                // Only name the two commands observed on the player's inventory tab.
                case 18:return s[33]==1?SELL:OPTIONS;
                case 20:return s[33]==1?MOVE:OPTIONS;
                case 28:case 34:return CONFIRM;
                case 55:return EXIT;
            }
        }
        return GENERIC;
    }
    String[] row=GENERIC;
    int screen,state,ticket,tab=-1,focus,version;
    private int desired=-1,expected=-1,subject;
    // Index 5 in a different weapon tree is a different node, even at the same focus.
    private static int subject(int screen,int[] s){
        if(screen==1)return s[31];
        if(screen==2)return s[32]==SomStation.TREE?s[33]:s[34];
        if(screen==3&&(s[32]==18||s[32]==20))return s[33];
        return s[32]==SomStation.SHOP?s[40]:0;
    }
    private long validTo,next,blockUntil;
    void clear(){screen=0;ticket=state=focus=0;tab=-1;row=GENERIC;stop();blockUntil=0;version++;}
    private static int state(int screen,int[] s){return screen==1?s[22]:s[32];}
    private static int tab(int screen,int[] s){
        return screen==3&&(s[32]==8||s[32]==51)&&s[39]==1?s[33]:-1;
    }
    private static int focus(int screen,int[] s){
        return screen==1?s[30]:SomStation.id(s,SomStation.page(s));
    }
    boolean disabled(int i){return i==5&&(row==SPENT||row==LOCKED||row==POOR);}
    boolean named(){return tab>=0&&tab<3&&row!=GENERIC;}
    boolean selected(int i){return named()&&i==6+tab;}
    boolean grid(int[] s){return screen==1?state==3&&s[31]>0:SomStation.page(s)!=0;}
    boolean busy(){return desired>=0;}
    void stop(){desired=expected=-1;}
    boolean guarded(long now){return now<blockUntil;}
    void applied(long now){blockUntil=now+300;}
    // 2 = cancel old page inputs, 1 = focus/labels only. Never cancel selection at an intermediate focus.
    int update(int pane,int[] s,long now){
        String[] nextRow=keys(pane,s);
        int nextState=state(pane,s),nextTab=tab(pane,s),nextFocus=focus(pane,s),nextSubject=subject(pane,s);
        boolean page=screen!=pane||state!=nextState||ticket!=s[20];
        boolean change=page||(tab!=nextTab&&nextState!=51)||subject!=nextSubject;
        if(!change&&row==nextRow&&tab==nextTab&&focus==nextFocus)return 0;
        if(page||nextTab!=tab&&nextTab!=expected)stop();
        row=nextRow;screen=pane;state=nextState;subject=nextSubject;ticket=s[20];tab=nextTab;focus=nextFocus;version++;
        if(change)blockUntil=Math.max(blockUntil,now+210);
        return change?2:1;
    }
    boolean matches(int[] s){
        return s[0]!=0&&(s[1]&0x40000000)==0&&(screen==s[4]||screen==1&&s[4]==0&&(s[1]&0x200000)!=0)
            &&ticket==s[20]&&subject==subject(screen,s)&&state==state(screen,s)&&focus==focus(screen,s)&&tab==tab(screen,s)&&row==keys(screen,s);
    }
    // Navigate only through adjacent tabs, waiting for the game to acknowledge each change.
    // On the three-icon screen only, A enters the selected page. No transaction can be issued here.
    void choose(int index,long now){
        stop();
        if(!named()||index<0||index>2)return;
        desired=index;next=now;validTo=now+1150;
    }
    int advance(long now){
        if(!busy())return 0;
        if(!named()||now>validTo){stop();return 0;}
        if(now<next||expected>=0&&tab!=expected)return 0;
        if(tab==desired){
            if(state==51&&guarded(now))return 0;
            stop();
            if(state==51){applied(now);return 4096;}
            return 0;
        }
        boolean right=desired>tab;
        expected=tab+(right?1:-1);next=now+205;
        return state==51?(right?8:4):(right?512:256);
    }
}
