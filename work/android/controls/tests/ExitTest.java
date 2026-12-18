package io.github.ds2port;
import java.util.Collections;
public final class ExitTest {
    static String check(String note,int pid,long gap,String signal,String crash){
        GameJournal.Run run=new GameJournal.Run("startMs=100 pid=2\nlogModifiedMs=202\n"+note,
                crash.getBytes(),new byte[]{1});
        ReportChoices.Exit exit=new ReportChoices.Exit(220+gap,pid,true,
                "exitMs=220 pid="+pid+" reason="+signal+" rssKiB=100\n");
        return ReportChoices.list(Collections.singletonList(run),Collections.singletonList(exit)).get(0).title;
    }
    public static void main(String[] args){
        String expected="guardMs=220 guard=return_launcher temp_dC=302\n";
        String sig="SIGNALED(2) status=9";
        String label=check(expected,2,10,sig,"");
        if(!label.contains("返回启动器")||label.contains("异常"))throw new AssertionError(label);
        if(!check(expected,2,2600,sig,"").contains("异常")||
            !check(expected,2,10,sig,"SIGSEGV").contains("异常")||
            !check(expected,2,10,"NATIVE_CRASH(5) status=11","").contains("异常")||
            !check("",2,10,sig,"").contains("异常")||
            !check(expected.replace("220","xx"),2,10,sig,"").contains("异常")||
            !check(expected.replace("return_launcher","other"),2,10,sig,"").contains("异常")||
            !check(expected,2,-10,sig,"").contains("异常"))
            throw new AssertionError("exit evidence hidden");
        System.out.println("PASS 8 exit classifications");
    }
}
