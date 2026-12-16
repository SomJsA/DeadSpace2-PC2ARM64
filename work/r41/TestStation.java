package io.github.ds2port;
import java.nio.file.*;
public class TestStation {
    private static int checks;
    static void ok(boolean value,String msg){
        checks++;if(!value)throw new AssertionError(msg);
    }
    static float xx(int[] s,int i){return 1188+1080*(-.271f+.091f*s[SomStation.idx(i)]);}
    static float yy(int[] s,int i){return 1080*(.530f-.0638f*s[SomStation.idx(i)+1]);}
    static void point(SomStation a,int[] s,int i){a.tap(s,xx(s,i),yy(s,i),2376,1080,0);}
    public static void main(String[] args)throws Exception{
        int[] s=new int[220];
        s[4]=2;s[32]=4;s[34]=6;s[39]=1;
        SomStation a=new SomStation();
        s[35]=16;s[36]=18; // a stale cursor is retained on return from the tree
        for(int from=0;from<6;from++)for(int to=0;to<6;to++){
            s[33]=from;a.tap(s,1260,243+64.4f*to,2376,1080,0);
            for(int j=0;j<7;j++){
                int d=a.advance(s,210*j);
                if(d==0)break;
                ok(d==1||d==2,"list only");
                ok(a.advance(s,210*j+180)==0,"no repeated key");
                s[33]+=d==1?-1:1;
            }
            ok(s[33]==to&&!a.moving(),"wrong row");
        }
        s[33]=4;s[32]=11;
        int j=40;
        for(String v:Files.readString(Path.of(args[0])).split(","))s[j++]=Integer.parseInt(v);
        for(int from=1;from<=18;from++)for(int to=1;to<=18;to++){
            s[35]=from;point(a,s,to);
            for(int step=0;step<31;step++){
                int d=a.advance(s,181*step);if(d==0)break;
                ok(d==1||d==2||d==4||d==8,"direction only");
                ok(a.advance(s,181*step+177)==0,"must wait for focus");
                s[35]=s[SomStation.idx(s[35])+2+Integer.numberOfTrailingZeros(d)];
                ok(s[35]>0&&s[35]<=18,"invalid edge");
            }
            ok(s[35]==to&&!a.moving(),from+" -> "+to);
        }
        s[35]=1;
        ok(SomStation.hit(s,1095,366,2376,1080)==16,"measured node");
        ok(SomStation.hit(s,1192,215,2376,1080)==0,"background");
        point(a,s,18);ok(a.advance(s,0)!=0,"begin");s[32]=14;
        ok(a.advance(s,450)==0&&!a.moving(),"dialog");
        s[32]=11;point(a,s,17);a.advance(s,0);
        ok(a.advance(s,900)==0&&!a.moving(),"timeout");
        point(a,s,17);a.advance(s,0);s[35]=4;
        ok(a.advance(s,250)==0&&!a.moving(),"unexpected focus");
        s[35]=1;point(a,s,16);s[33]=5;
        ok(a.advance(s,190)==0&&!a.moving(),"switched tree");
        s[33]=4;point(a,s,16);s[4]=0;
        ok(a.advance(s,181)==0&&!a.moving(),"exited");
        System.out.println("PASS R40 bench "+checks+" checks, 36 list pairs, 324 directed node pairs");
        int before=checks;
        s[4]=3;s[32]=51;s[33]=0;s[34]=0;
        a.tap(s,1617,449,2376,1080,0);
        ok(a.goal()==3&&a.advance(s,0)==8,"chooser right");
        s[33]=1;ok(a.advance(s,215)==8,"chooser next");
        s[33]=2;ok(a.advance(s,420)==0&&!a.moving(),"chooser stop");
        s[32]=8;s[33]=0;s[35]=0;s[36]=0;s[37]=6;s[38]=3;
        int[][] xy={{362,109},{400,109},{439,109},{481,109},{522,109},{566,109},
                    {360,145},{399,145},{437,145},{479,146},{520,147},{563,147},
                    {358,182},{396,183},{436,184},{476,184},{517,186},{558,186}};
        int pairs=0;
        for(int max:new int[]{1,5,6,7,11,12,13,16,18,19,24,35,105}){
            for(int tab=0;tab<3;tab++){
                s[33]=tab;s[40]=max;s[34]=Math.max(0,(max+5)/6-3);
                int valid=max-6*s[34];
                for(int start=0;start<valid;start++)for(int to=0;to<18;to++){
                    s[35]=start/6;s[36]=start%6;
                    for(int h:new int[]{540,720,1080,1620}){
                        float w=h*2.2f;
                        float x=w*.5f+(xy[to][0]-396)*h/360f;
                        float y=xy[to][1]*h/360f;
                        int hit=SomStation.hit(s,x,y,w,h);
                        ok(hit==(to>=valid?0:6*s[34]+1+to),"grid "+max+" -> "+to);
                    }
                    a.tap(s,xy[to][0]*3f,xy[to][1]*3f,2376,1080,0);
                    if(to>=valid){ok(!a.moving(),"empty cell");continue;}
                    for(int step=0;step<10;step++){
                        int d=a.advance(s,190*step);
                        if(d==0)break;
                        ok(d==1||d==2||d==4||d==8,"no action or confirm");
                        if(d==1)s[35]--;if(d==2)s[35]++;if(d==4)s[36]--;if(d==8)s[36]++;
                        ok(s[35]>=0&&s[35]<3&&s[36]>=0&&s[36]<6,"row/col bounds");
                        ok(s[35]*6+s[36]<valid,"short last row");
                    }
                    ok(!a.moving()&&s[35]*6+s[36]==to,"shop "+start+"->"+to);
                    pairs++;
                }
            }
        }
        s[33]=0;s[34]=0;s[35]=0;s[36]=0;s[40]=16;
        ok(SomStation.hit(s,1552,441,2376,1080)==11,"probe 11");
        ok(SomStation.hit(s,1072,544,2376,1080)==13,"probe 13");
        ok(SomStation.hit(s,1680,553,2376,1080)==0,"probe empty");
        a.tap(s,1552,441,2376,1080,0);s[33]=1;
        ok(a.advance(s,190)==0&&!a.moving(),"changed tab");
        a.tap(s,1552,441,2376,1080,0);s[34]=1;
        ok(a.advance(s,190)==0&&!a.moving(),"changed scroll position");
        a.tap(s,1552,441,2376,1080,0);s[40]--;
        ok(a.advance(s,190)==0&&!a.moving(),"changed inventory");
        s[32]=12;ok(SomStation.hit(s,1552,441,2376,1080)==0,"confirmation dialog");
        System.out.println("PASS R40 store "+(checks-before)+" checks, "+pairs+" valid pairs");
    }
}
