package io.github.ds2port;
import io.github.ds2port.RefreshPlan.Mode;

public class TestRefresh {
    static Mode mode(int id,float hz){ return new Mode(id,1264,2780,hz); }
    static void ensure(boolean ok){if(!ok)throw new AssertionError();}
    static void expect(int target,boolean auto, Mode current,Mode[] modes,int effective,int id,int guestHz){
        RefreshPlan plan=RefreshPlan.select(target,auto,current,modes);
        ensure(plan.cap==effective && plan.guestHz==guestHz);
        ensure((plan.preferred==null?0:plan.preferred.id)==id);
    }
    public static void main(String[] args){
        Mode a=mode(2,59.94f),b=mode(3,90f),c=mode(1,119.88f),bad=new Mode(5,1080,2376,120);
        Mode[] pje={c,a,b};
        expect(45,true,a,pje,45,3,90);
        expect(90,true,c,pje,90,3,90);
        expect(120,true,a,pje,120,1,120);
        expect(30,true,b,pje,30,2,60);
        expect(60,true,b,pje,60,2,60);
        expect(120,true,a,new Mode[]{a,b,bad},90,3,90);
        expect(90,true,a,new Mode[]{bad},60,2,60);
        expect(45,true,a,new Mode[]{a,c},45,1,120);
        expect(90,true,a,new Mode[]{a,c},90,1,120);
        expect(45,false,a,pje,45,0,60);
        expect(60,false,b,pje,60,0,90);
        expect(120,true,null,null,60,0,60);
        expect(30,true,mode(5,30),null,30,5,60);
        expect(45,true,a,new Mode[]{null,mode(5,Float.NaN),mode(6,-1),mode(7,89.91f)},45,7,90);
        expect(90,true,a,new Mode[]{mode(5,180)},90,5,180);
        expect(120,true,a,new Mode[]{mode(4,144)},120,4,144);
        expect(999,true,a,pje,30,2,60);
        int count=0;
        for(int bits=1;bits<=31;bits++)for(int fps:new int[]{30,45,60,90,120}){
            Mode[] list={a,b,c,mode(4,144),mode(5,240)};
            Mode cur=null;
            for(int j=0;j<list.length;j++){if((bits & (1<<j))==0)list[j]=null;else cur=list[j];}
            RefreshPlan p=RefreshPlan.select(fps,true,cur,list);
            ensure(p.cap<=fps && p.preferred!=null && p.preferred.hz+.6f>=p.cap);
            for(Mode m:list)if(m!=null && RefreshPlan.multiple(m.hz,p.cap)){
                ensure(RefreshPlan.multiple(p.preferred.hz,p.cap));
                ensure(p.preferred.hz<=m.hz+.55f);
            }
            count++;
        }
        System.out.println("PASS RefreshPlan. 17 explicit cases + "+count+" combinations");
    }
}
