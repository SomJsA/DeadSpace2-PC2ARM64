package io.github.ds2port;
import java.nio.file.*;
import static io.github.ds2port.SomStation.*;
class GameActivity {
    int writes,goal,offset;
    boolean accept=true;
    boolean nativeFocus(int[] data,int target,int top){
        if(target!=0)writes++;
        goal=target;offset=top;
        return accept;
    }
}
/** Uses the same observer interface, checks the single native transition and its final destination. */
public class TestDirect {
    static int checks,transfers;
    static void ok(boolean b){checks++;if(!b)throw new AssertionError("check "+checks);}
    static final GameActivity game=new GameActivity();
    static final int[][] cells={{362,109},{400,109},{439,109},{481,109},{522,109},{566,109},
            {360,145},{399,145},{437,145},{479,146},{520,147},{563,147},
            {358,182},{396,183},{436,184},{476,184},{517,186},{558,186}};
    static void selection(int[] s,int dest,int top,float x,float y){
        int page=page(s),from=id(s,page);
        SomDirect direct=new SomDirect();
        game.writes=0;
        ok(direct.select(game,s,dest,top,x,y,129,100,true));
        ok(game.writes==(from==dest?0:1));
        int direction=direct.transition(s);
        ok(direction==(from==dest?0:Integer.lowestOneBit(direction)));
        if(from!=dest){
            ok(direction==1||direction==2||direction==4||direction==8);
            if(page==TREE)ok(s[idx(from)+2+Integer.numberOfTrailingZeros(direction)]>0);
            if(page==LIST)ok(direction==(dest<from?1:2));
        }
        if(from!=dest){
            ok(direct.poll(game,s,112)==0);
            ok(direct.moving()&&game.goal==dest&&game.offset==top);
            if(page==TREE)s[35]=dest;
            if(page==LIST)s[33]=dest-1;
            if(page==SHOP){s[34]=top;s[35]=(dest-1)/6-top;s[36]=(dest-1)%6;}
        }
        ok(direct.transition(s)==0);
        ok(direct.poll(game,s,135)==1);
        ok(!direct.moving()&&direct.poll(game,s,149)==0&&game.writes<=1);
        ok(id(s,page)==dest);
        transfers++;
    }
    public static void main(String[] args)throws Exception{
        int[] s=new int[220];
        s[4]=2;s[32]=LIST;s[34]=6;s[39]=1;s[20]=77;
        for(int from=0;from<6;from++)for(int to=0;to<6;to++){
            s[33]=from;
            int k=hit(s,1260,243+64.4f*to,2376,1080);
            ok(k==to+1);selection(s,k,0,1260,243+64.4f*to);
        }
        s[33]=4;s[32]=TREE;s[36]=18;
        int j=40;
        for(String z:Files.readString(Path.of(args[0])).split(","))s[j++]=Integer.parseInt(z);
        for(int from=1;from<=18;from++)for(int to=1;to<=18;to++){
            s[35]=from;
            float x=1188+1080*(-.271f+.091f*s[idx(to)]), y=1080*(.530f-.0638f*s[idx(to)+1]);
            ok(hit(s,x,y,2376,1080)==to);selection(s,to,0,x,y);
        }
        int base=transfers;
        s[4]=3;s[32]=SHOP;s[37]=6;s[38]=3;
        int[][] sizes={{2376,1080},{1280,720},{960,720},{2400,1080},{1334,750}};
        for(int n:new int[]{1,5,6,7,11,12,13,16,18,19,24,29,31,35,105})for(int tab=0;tab<3;tab++){
            s[33]=tab;s[40]=n;
            for(int top=0;top<=Math.max(0,(n+5)/6-3);top++){
                int max=Math.min(18,n-6*top);
                for(int from=0;from<max;from++)for(int to=0;to<18;to++){
                    s[34]=top;s[35]=from/6;s[36]=from%6;
                    for(int[] size:sizes){
                        float x=size[0]*.5f+(cells[to][0]-396)*size[1]/360f;
                        float y=cells[to][1]*size[1]/360f;
                        int target=hit(s,x,y,size[0],size[1]);
                        ok(target==(to<max?6*top+to+1:0));
                        if(target!=0){
                            selection(s,target,top,x,y);
                            s[35]=from/6;s[36]=from%6;
                        }
                    }
                }
            }
        }
        s[33]=0;s[34]=0;s[35]=2;s[36]=0;s[40]=31;
        SomDirect slide=new SomDirect();ok(slide.scroll(game,s,2,100));ok(slide.transition(s)==2);
        ok(slide.target()==25);s[34]=2;ok(slide.poll(game,s,134)==1);
        ok(slide.scroll(game,s,-2,300));ok(slide.transition(s)==1);
        s[34]=0;ok(slide.poll(game,s,332)==1);ok(!slide.scroll(game,s,-1,500));
        s[33]=0;s[34]=0;s[35]=2;s[36]=0;s[40]=16;
        for(int fault=0;fault<8;fault++){
            int[] t=s.clone();SomDirect d=new SomDirect();
            ok(d.select(game,t,13,0,1072,544,129,10,true));ok(d.poll(game,t,28)==1);
            ok(d.select(game,t,13,0,1072,544,129,168,true));
            if(fault==0)t[20]++;if(fault==1)t[33]=2;if(fault==2)t[40]=15;
            if(fault==3)t[32]=14;if(fault==4)t[4]=0;if(fault==5)t[39]=0;
            if(fault==6)t[36]=1;
            ok(d.poll(game,t,fault==7?800:184)!=2);ok(d.poll(game,t,1000)!=2);
        }
        System.out.println("PASS direct selection "+checks+" checks, "+base+" list/tree pairs and "+(transfers-base)+" store cases, five virtual sizes, no blind confirm");
    }
}