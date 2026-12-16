package io.github.ds2port;
import static io.github.ds2port.SomLayout.*;
class TestSom {
    static int checks;
    static void ok(boolean pass,String text){checks++;if(!pass)throw new AssertionError(text);}
    public static void main(String[] args){
        for(int[] s:new int[][]{{2376,1080,211,121,90,96},{1334,750,0,20,0,15},{1920,1080,82,54,0,60},{1440,1080,0,60,0,40},{2340,1080,0,48,134,44},{1080,720,30,38,55,35},{960,540,55,28,45,32}}){
            SomLayout q=new SomLayout();q.fit(s[0],s[1],s[2],s[3],s[4],s[5]);
            for(int k=0;k<COUNT;k++){
                ok(q.in(k,q.x[k],q.y[k]),"hit "+k);
                ok(q.overlaps(k)==-1,"default overlap "+s[0]+" "+k+" "+q.overlaps(k));
                ok(q.y[k]>=q.t+.56f*q.u&&q.y[k]<=q.b-.56f*q.u,"safeY");
                ok(q.x[k]>=q.l+.55f*q.u&&q.x[k]<=q.r-.55f*q.u,"safeX");
            }
            for(int k:new int[]{RIG,NAV}){
                for(int x:new int[]{0,s[0],s[0]/2})for(int y:new int[]{0,s[1],s[1]/2}){
                    q.change(k,x,y);
                    ok(q.sector(k,0,0)==-1,"center");
                    ok(q.sector(k,-q.u*q.hx(k),-q.u*q.hy(k))==-1,"outside");
                    for(int i=0;i<4;i++){
                        float a=q.fanX(k,i),b=q.fanY(k,i);
                        ok(q.sector(k,a-q.x[k],b-q.y[k])==i,"fan "+i);
                        ok(a>=q.l+.96f*q.u&&a<=q.r-.96f*q.u&&b>=q.t+.50f*q.u&&b<=q.b-.50f*q.u,"fan edge "+s[0]+" "+k+" "+x+" "+y+" "+i+" "+a+" "+b);
                    }
                }
                q.defaults();
            }
            ok(q.y[STRIKE]-q.t>q.u,"strike insets");
            q.change(STRIKE,0,0);ok(q.y[STRIKE]-q.t>q.u,"safe edit");
            q.defaults();q.change(BAG,q.cardX(1),q.cardY(1));ok(q.overlaps(BAG)!=-1,"bad card placement");
            q.defaults();q.change(USE,q.x[TK],q.y[TK]);ok(q.overlaps(USE)==TK,"bad placement");
            int[] data=new int[32];data[8]=1;data[10]=9;data[12]=4;data[14]=5;data[16]=3;
            ok(java.util.Arrays.equals(q.others(data),new int[]{0,1,3}),"exclude active");
            data[8]=15;data[10]=0;
            ok(java.util.Arrays.equals(q.others(data),new int[]{3,-1,-1}),"skip invalid");
        }
        ok(swipe(0,-52,50)==1&&swipe(4,56,50)==2&&swipe(30,20,15)==0&&swipe(0,11,12)==0,"strike");
        ok(toggle(1)&&toggle(2)&&!toggle(4)&&!toggle(5),"secondary action");
        System.out.println("PASS SomLayout "+checks+" checks");
    }
}
