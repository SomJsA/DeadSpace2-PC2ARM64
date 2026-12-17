package io.github.ds2port;

import java.text.SimpleDateFormat;
import java.util.*;
import static io.github.ds2port.GameJournal.Run;

/** Choices refer to immutable snapshots of the log bytes, never to rotating slot numbers. */
final class ReportChoices {
    static final class Exit {
        final long ms;
        final int pid;
        final boolean abnormal;
        final String text;
        Exit(long ms,int pid,boolean abnormal,String text) {
            this.ms=ms;
            this.pid=pid;
            this.abnormal=abnormal;
            this.text=text;
        }
    }
    static final class Choice {
        final long stamp;
        final String title, detail, scope;
        final List<Run> runs;
        final List<Exit> exits;
        Choice(long stamp,String title,String detail,String scope,List<Run> runs,List<Exit> exits) {
            this.stamp=stamp;
            this.title=title;
            this.detail=detail;
            this.scope=scope;
            this.runs=runs;
            this.exits=exits;
        }
        String history() {
            StringBuilder out=new StringBuilder("scope=").append(scope).append(" selectedMs=").append(stamp).append('\n');
            for(Exit e:exits)out.append(e.text);
            return out.append("exitCount=").append(exits.size()).append('\n').toString();
        }
    }
    private static String time(long stamp,boolean day) {
        return stamp>0?new SimpleDateFormat(day?"yyyy-MM-dd HH:mm:ss":"HH:mm:ss",Locale.US).format(new Date(stamp)):"时间未知";
    }
    private static Exit nearest(Run run,List<Exit> exits,Set<Exit> used) {
        if(run.stamp<=0)return null;
        Exit result=null;
        for(Exit e:exits) {
            if(used.contains(e) || e.ms<run.start || e.ms<run.stamp)continue;
            if(run.pid>0 && run.pid!=e.pid)continue;
            // No PID on pre-journal launches. Only infer a possible match for
            // an exit within 2 seconds, and explicitly mark it as approximate.
            if(e.ms-run.stamp>(run.pid>0?120000:2000))continue;
            if(result==null || e.ms<result.ms)result=e;
        }
        return result;
    }
    static List<Choice> list(List<Run> runs,List<Exit> exits) {
        ArrayList<Choice> choices=new ArrayList<>();
        Set<Exit> used=new HashSet<>();
        for(Run run:runs) {
            Exit exit=nearest(run,exits,used);
            if(exit!=null)used.add(exit);
            boolean fault=run.fault() || (exit!=null && exit.abnormal && run.pid>0);
            long stamp=run.stamp>0?run.stamp:run.start;
            String title=time(stamp,true)+"  ·  "+run.title+(fault?"  ·  异常":"");
            String detail=run.stamp>0?"日志最后更新":"启动时间";
            if(run.start>0 && run.stamp>0)detail+="  /  启动 "+time(run.start,false);
            if(exit!=null)detail+=(run.pid>0?"  /  退出 ":"  /  相近退出 ")+time(exit.ms,false);
            String scope="single source="+(run.prefix.isEmpty()?"live":run.prefix.replace("/",""))
                    +" exitMatch="+(exit==null?"none":run.pid>0?"pid-and-time":"nearby-time-only");
            choices.add(new Choice(stamp,title,detail,scope,Collections.singletonList(run),
                    exit==null?Collections.emptyList():Collections.singletonList(exit)));
        }
        for(Exit exit:exits)if(!used.contains(exit) && exit.abnormal) {
            choices.add(new Choice(exit.ms,time(exit.ms,true)+"  ·  系统异常退出",
                    "仅系统记录，未找到匹配的游戏日志","exit",Collections.emptyList(),Collections.singletonList(exit)));
        }
        choices.sort((a,b)->Long.compare(b.stamp,a.stamp));
        if(choices.size()!=1 || exits.size()!=choices.get(0).exits.size()) {
            String title=runs.isEmpty()?"系统退出记录":"全部记录";
            choices.add(new Choice(0,title,runs.size()+" 次运行  /  "+exits.size()+" 条系统退出记录",
                    "all",runs,exits));
        }
        return choices;
    }
}
