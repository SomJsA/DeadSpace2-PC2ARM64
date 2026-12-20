package io.github.ds2port;

/** One request goes to the game's own menu thread. A request can only select.
 * A second tap on the same purchasable item may emit ONE native confirm after
 * focus is acknowledged. Never confirm a replacement page, sale or dialog. */
final class SomDirect {
    private int page,tab,epoch,top,count,goal;
    private int previous,previousEpoch,previousTop,previousCount;
    private long when,until,started,blocked;
    private boolean confirm,edgePending;
    private float x,y;
    boolean moving(){return goal!=0;}
    boolean confirming(){return confirm;}
    int target(){return goal;}
    long elapsed(long now){return now-started;}
    void reset(GameActivity game){
        if(goal!=0)game.nativeFocus(null,0,0);
        goal=previous=0;confirm=edgePending=false;
    }
    void lockOut(GameActivity game,long now){
        reset(game);blocked=now+480;
    }
    private boolean sameShopTap(int[] s,int id,int offset,float px,float py,float unit,long t){
        return id>0&&id==previous&&t>=when&&t-when<=400&&t>=blocked&&
            SomStation.page(s)==SomStation.SHOP&&s[33]==0&&previousEpoch==s[20]&&
            previousTop==offset&&previousCount==s[40]&&Math.hypot(px-x,py-y)<.70*unit;
    }
    void down(GameActivity game,int[] s,int id,float px,float py,float unit,long t){
        if(!sameShopTap(s,id,s[34],px,py,unit,t))reset(game);
    }
    boolean inContext(int[] s){
        return page==SomStation.page(s)&&epoch==s[20]&&
           (page==SomStation.LIST?s[34]==count:
            page==SomStation.TREE?s[33]==tab&&s[36]==count:
            page==SomStation.SHOP&&s[33]==tab&&count==s[40]);
    }
    boolean focused(int[] s){
        return inContext(s)&&goal==SomStation.id(s,page)&&(page!=SomStation.SHOP||top==s[34]);
    }
    boolean select(GameActivity game,int[] s,int id,int offset,float px,float py,float unit,long t,boolean tap){
        int k=SomStation.page(s);
        if(id<1||s[20]==0||!(k==SomStation.SHOP||k==SomStation.LIST||k==SomStation.TREE)){
            reset(game);return false;
        }
        boolean buy=tap&&k==SomStation.SHOP&&s[33]==0&&t>=blocked;
        boolean repeat=buy&&sameShopTap(s,id,offset,px,py,unit,t);
        boolean reuse=repeat&&goal==id&&inContext(s)&&top==offset&&t<=until;
        page=k;epoch=s[20];tab=s[33];top=offset;
        count=k==SomStation.SHOP?s[40]:k==SomStation.TREE?s[36]:s[34];
        started=t;until=t+325;goal=id;confirm=repeat;
        when=t;x=px;y=py;previous=buy&&!repeat?id:0;
        previousEpoch=epoch;previousCount=count;previousTop=offset;
        if(reuse||SomStation.id(s,k)==id&&(k!=SomStation.SHOP||s[34]==offset))return true;
        if(!game.nativeFocus(s,id,offset)){reset(game);return false;}
        edgePending=true;return true;
    }
    // Enter precisely one native selection transition, which also retires the
    // old detail view. AOT direction handlers consume the requested destination.
    // There is no follow-up walk and no directional event on a repeated cell.
    int transition(int[] s){
        if(!edgePending||goal==0||!inContext(s))return 0;
        edgePending=false;
        int at=SomStation.id(s,page);
        if(at==goal&&(page!=SomStation.SHOP||s[34]==top))return 0;
        if(page==SomStation.LIST)return goal<at?1:2;
        if(page==SomStation.TREE){
            if(at<=0||at>count)return 0;
            int base=SomStation.idx(at)+2;
            for(int d=0;d<4;d++)if(s[base+d]>0&&s[base+d]<=count&&s[base+d]!=at)return 1<<d;
            return 0;
        }
        if(page!=SomStation.SHOP||at<=0||at>count)return 0;
        if(s[34]!=top&&at>6&&top<s[34])return 1;
        if(s[34]!=top&&at+6<=count&&top>s[34])return 2;
        if(s[36]>0)return 4;
        if(at<count)return 8;
        return at>6?1:0;
    }
    // Scroll one or two rows without a directional walk and keep focus in bounds.
    boolean scroll(GameActivity game,int[] s,int rows,long t){
        if(SomStation.page(s)!=SomStation.SHOP)return false;
        int off=Math.max(0,Math.min(s[34]+rows,(s[40]+5)/6-3));
        if(off==s[34])return false;
        int id=Math.min(s[40],1+6*(off+s[35])+s[36]);
        return select(game,s,id,off,0,0,0,t,false);
    }
    // 0 pending, 1 moved, 2 second tap acknowledged, -1 invalidated.
    int poll(GameActivity game,int[] s,long t,boolean allowConfirm){
        if(goal==0)return 0;
        if(t>until||!inContext(s)){reset(game);return -1;}
        if(!focused(s)||confirm&&!allowConfirm)return 0;
        boolean buy=confirm&&page==SomStation.SHOP&&tab==0&&t>=blocked;
        confirm=edgePending=false;goal=0;
        if(buy){lockOut(game,t);return 2;}
        return 1;
    }
}
