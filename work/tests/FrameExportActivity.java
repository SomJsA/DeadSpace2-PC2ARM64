package io.github.ds2port;

import android.app.Activity;
import android.os.Bundle;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructStat;
import android.util.Log;
import java.io.*;
import java.security.MessageDigest;

/** Diagnostic only. No external path arguments, no game start, no exported content URI. */
public final class FrameExportActivity extends Activity {
    private static final String TAG="DS2FrameCheck";
    private static final int SIZE=3456000;
    private static void require(boolean ok, String msg) throws IOException {
        if(!ok)throw new IOException(msg);
    }
    private static String digest(File file,FileOutputStream output) throws Exception {
        StructStat st=Os.lstat(file.getPath());
        require(OsConstants.S_ISREG(st.st_mode) && st.st_size==SIZE, "unexpected file");
        MessageDigest md=MessageDigest.getInstance("SHA-256");
        int n,count=0;
        try (FileInputStream in=new FileInputStream(file)) {
            byte[] b=new byte[65536];
            while((n=in.read(b))!=-1) {
                count+=n;
                require(count<=SIZE,"bad size");
                md.update(b,0,n);
                if(output!=null)output.write(b,0,n);
            }
        }
        require(count==SIZE,"short input");
        StringBuilder hex=new StringBuilder();
        for(byte b:md.digest())hex.append(Integer.toHexString((b&255)+256).substring(1));
        return hex.toString();
    }
    private void verifyFrame() throws Exception {
        File root=getExternalFilesDir(null);
        require(root!=null,"no external files dir");
        File src=new File(root,"r33aa.rgb"),dst=new File(getCacheDir(),"r33aa-export.rgb");
        StructStat st=Os.lstat(src.getPath());
        require(OsConstants.S_ISREG(st.st_mode) && st.st_size==SIZE && st.st_mtime==1797327347L, "not the captured frame");
        Log.i(TAG,"source bytes="+st.st_size+" time="+st.st_mtime+" inode="+st.st_ino);
        String clean=getIntent().getStringExtra("verifiedSha");
        if(clean==null) {
            require(dst.createNewFile(),"cache destination already exists");
            String first;
            try(FileOutputStream out=new FileOutputStream(dst)) {
                first=digest(src,out);out.getFD().sync();
            }
            require(first.equals(digest(dst,null)) && first.equals(digest(src,null)),"integrity failed");
            Log.i(TAG,"EXPORTED bytes="+SIZE+" sha256="+first);
        } else {
            require(clean.matches("[0-9a-f]{64}") && clean.equals(digest(src,null)) &&
                    clean.equals(digest(dst,null)), "confirmation did not match both copies");
            StructStat check=Os.lstat(src.getPath());
            require(st.st_ino==check.st_ino && st.st_mtime==check.st_mtime && st.st_size==check.st_size,"input changed");
            require(src.delete(),"cannot remove verified sample");
            require(dst.delete(),"cannot remove verified cache copy");
            Log.i(TAG,"CLEANED sha256="+clean);
        }
    }
    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        try {verifyFrame();} catch(Exception ex){Log.e(TAG,"FAILED "+ex.toString());}
        finally {finish();}
    }
}