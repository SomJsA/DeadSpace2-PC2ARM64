package io.github.ds2port;

/** Recognise an intentional double-back exit only if the game session itself recorded it. */
final class SessionExit {
    static boolean launcher(GameJournal.Run run,ReportChoices.Exit exit){
        if(run.fault()||run.pid<=0||exit==null||exit.pid!=run.pid||!exit.abnormal||
            !exit.text.contains(" reason=SIGNALED(2) status=9 "))return false;
        for(String line:run.info.split("\n")){
            if(!line.startsWith("guardMs=")||!line.contains(" guard=return_launcher "))continue;
            try{
                long when=Long.parseLong(line.substring(8,line.indexOf(' ')));
                return when>0&&when>=run.start&&exit.ms>=when&&exit.ms-when<=2500;
            }catch(RuntimeException malformed){return false;}
        }
        return false;
    }
}
