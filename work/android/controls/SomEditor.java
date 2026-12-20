package io.github.ds2port;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.function.IntConsumer;
import android.graphics.*;
import android.os.Bundle;
import android.view.*;
import android.widget.Toast;
import static io.github.ds2port.SomLayout.*;

/** Edits a private draft. Only Save changes the selected profile on disk. */
public final class SomEditor extends Activity {
    Board board;
    boolean dv;
    static final int IMPORT=51,EXPORT=52;
    void toast(String text){Toast.makeText(this,text,Toast.LENGTH_SHORT).show();}
    void document(boolean save){
        Intent i=new Intent(save?Intent.ACTION_CREATE_DOCUMENT:Intent.ACTION_OPEN_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE).setType(save?"application/json":"*/*");
        if(save)i.putExtra(Intent.EXTRA_TITLE,"DS2-"+board.q.id()+".json");
        try{startActivityForResult(i,save?EXPORT:IMPORT);}
        catch(android.content.ActivityNotFoundException e){toast("没有可用的文件选择器");}
    }
    @Override protected void onSaveInstanceState(Bundle b){
        super.onSaveInstanceState(b);
        try{b.putString("draft",SomProfiles.encode(board.q));b.putInt("panel",board.panel);}catch(Exception ignored){}
    }
    @Override protected void onActivityResult(int req,int result,Intent data){
        super.onActivityResult(req,result,data);
        if(result!=RESULT_OK||data==null||data.getData()==null)return;
        final android.net.Uri uri=data.getData();
        if(!"content".equals(uri.getScheme())){toast("请选择系统文件管理器中的文件");return;}
        // Read at most 32 KiB. No access to any sibling or other user document.
        if(req!=IMPORT&&req!=EXPORT)return;
        final String snapshot;
        try{snapshot=SomProfiles.encode(board.q);}catch(Exception e){toast("配置无效");return;}
        board.setEnabled(false);
        new Thread(()->{
            SomLayout decoded=null;
            boolean ok=false;
            try{
                if(req==IMPORT)decoded=SomProfiles.decode(dv,SomProfiles.read(getContentResolver().openInputStream(uri)));
                else try(OutputStream out=getContentResolver().openOutputStream(uri,"wt")){
                    out.write(snapshot.getBytes(StandardCharsets.UTF_8));
                }
                ok=true;
            }catch(Exception ignored){}
            final SomLayout value=decoded;
            final boolean success=ok;
            runOnUiThread(()->{
                if(isFinishing()||isDestroyed())return;
                board.setEnabled(true);
                if(!success)toast(req==EXPORT?"导出失败":"请选择同一方案的有效 JSON 文件");
                else if(value!=null){board.setDraft(value);toast("已导入预览，点保存后生效");}
                else toast("已导出当前方案");
            });
        },"DS2-layout").start();
    }
    @Override protected void onCreate(Bundle b){
        super.onCreate(b);
        getWindow().setFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN,WindowManager.LayoutParams.FLAG_FULLSCREEN);
        dv=getIntent().getIntExtra("mode",SomProfiles.SOM)==SomProfiles.DV;
        immersive();board=new Board();
        if(b!=null&&b.containsKey("draft"))try{
            board.q=SomProfiles.decode(dv,b.getString("draft"));board.panel=b.getInt("panel",0);
        }catch(Exception ignored){}
        setContentView(board);
    }
    void immersive(){getWindow().getDecorView().setSystemUiVisibility(0x1706);}
    @Override public void onWindowFocusChanged(boolean f){super.onWindowFocusChanged(f);if(f)immersive();}
    final class Board extends View {
        SomLayout q=SomProfiles.load(SomEditor.this,dv);final SomArt a=new SomArt();
        int grab=-1,id=-1,panel=0,control=-1;
        float startX,startY; boolean moved,swapTools;
        float dx,dy,ox,oy;
        final String[] tools={"常用","展开","按键","偏好","取消","保存"};
        Board(){super(SomEditor.this);setContentDescription(q.title()+" · 拖动定位，轻点编辑");}
        @Override public WindowInsets onApplyWindowInsets(WindowInsets i){post(()->{SomArt.fit(this,q);invalidate();});return i;}
        @Override protected void onSizeChanged(int w,int h,int a,int b){SomArt.fit(this,q);}
        boolean show(int k){return q.visible(k,panel==1);}
        float toolX(int k){return (q.l+q.r)/2+(k-2.5f)*1.36f*q.u;}
        float toolY(){return (panel==0)!=swapTools?q.t+2.28f*q.u:q.b-.64f*q.u;}
        int tool(float x,float y){
            if(Math.abs(y-toolY())>.51f*q.u)return -1;
            for(int i=0;i<tools.length;i++)if(Math.abs(toolX(i)-x)<.68f*q.u)return i;
            return -1;
        }
        @Override protected void onDraw(Canvas c){
            float u=q.u;c.drawColor(0xff08171e);
            Paint p=a.p;p.setColor(0x222c6067);p.setStrokeWidth(1);
            for(float x=q.w/2;x<q.w;x+=u){c.drawLine(x,0,x,q.h,p);c.drawLine(q.w-x,0,q.w-x,q.h,p);}
            for(float y=q.h/2;y<q.h;y+=u){c.drawLine(0,y,q.w,y,p);c.drawLine(0,q.h-y,q.w,q.h-y,p);}
            a.rect(c,(q.l+q.r)/2,(q.t+q.b)/2,q.r-q.l,q.b-q.t,.27f*u,0x00000000,0x4665a8ba);
            a.text(c,q.w/2,q.t+.49f*u,.39f*u,q.title()+(panel==0?"  ·  常用":"  ·  RIG"),SomArt.SKY);
            String hint=panel==0?"拖动定位  ·  轻点调大小  ·  点标题移动工具栏":"换枪区跟随 RIG  ·  点标题移动工具栏";
            if(grab>=0)hint=q.name(grab)+(q.overlaps(grab)>=0?"  ·  位置冲突":"  ·  松手放置");
            a.text(c,q.w/2,q.t+.99f*u,.265f*u,hint,0xffadcad3);
            if(panel==1)for(int n=0;n<3;n++){
                float x=q.cardX(n);
                float y=q.cardY(n);
                a.tag(c,x,y,u,1.94f,"槽位 "+(n+1),false);
            }
            if(q.edge&&panel==0){
                float edge=q.w*5f/6f;
                a.rect(c,(edge+q.w)/2,q.h/2,q.w-edge,q.h,0,0x0e6dd4d9,0x345aa397);
                a.text(c,(edge+q.w)/2,q.h*.52f,.23f*u,"轻点退瞄",0x99bdebef);
            }
            for(int k=0;k<COUNT;k++)if(show(k)){
                float x=q.x[k],y=q.y[k],zu=q.unit(k);a.opacity=q.alpha[k]==0?100:q.alpha[k];
                if(k==CHARGE){a.anchor(c,x,y,zu);a.text(c,x,y+.53f*u,.23f*u,"静滞",SomArt.SKY);}
                else if(q.inPanel(k))a.tag(c,x,y,zu,1.37f,q.name(k),grab==k);
                else a.ring(c,x,y,zu,q.name(k),grab==k);
                a.opacity=100;
            }
            if(!moved||grab<0)for(int i=0;i<tools.length;i++)a.tag(c,toolX(i),toolY(),u,1.26f,tools[i],i==5||panel==i);
        }
        void setDraft(SomLayout value){q=value;SomArt.fit(this,q);invalidate();}
        void list(String title,String[] labels,IntConsumer on){
            new AlertDialog.Builder(SomEditor.this,android.R.style.Theme_Material_Dialog_Alert)
                    .setTitle(title).setItems(labels,(d,i)->on.accept(i)).setNegativeButton("返回",null).show();
        }
        void choose(String title,int[] values,String suffix,int now,IntConsumer on){
            String[] label=new String[values.length];
            for(int i=0;i<values.length;i++)label[i]=(values[i]==now?"✓  ":"")+values[i]+suffix;
            list(title,label,i->{on.accept(values[i]);q.place();invalidate();});
        }
        String flag(boolean ok){return ok?"开":"关";}
        void keys(){
            String[] label=new String[COUNT];
            for(int k=0;k<COUNT;k++)label[k]=q.name(k)+"   ·   "+(q.hidden[k]?"已隐藏":q.visible(k,false)?"常用":"展开");
            list("按键与显示",label,this::key);
        }
        void key(int k){
            String[] labels={
                k==RIG?"RIG 保留触控":k==MAG?"瞄准弹药触控区    "+flag(!q.hidden[k]):q.hidden[k]?"显示按键":"隐藏按键",
                "按键大小    "+q.size[k]+"%","感应范围（宽和高）    "+q.area[k]+"%","不透明度    "+q.alpha[k]+"%",
                "恢复默认位置"
            };
            if(k==USE||k==TK||k==STRIKE||k==MAG){
                labels=java.util.Arrays.copyOf(labels,6);
                labels[5]=k==USE?"交互键手势  ·  轻点、四向、长按  ›":
                    k==TK?"持物时轻点右屏  ·  "+(q.project?"投射":"收取")+"  ›":
                    k==MAG?"待机换弹    "+reloadLabel(q.standbyMode)+"  ›":"顶部留白  ·  "+(q.compactTop?"紧凑":"标准")+"  ›";
            }
            list(q.name(k),labels,i->{
                if(i==5){if(k==USE)mapping();else if(k==TK)heldChoice();else if(k==MAG)reloadMode();else topChoice();return;}
                if(i==0&&k!=RIG){
                    if(k==AIM&&!q.edge&&!q.hidden[k]){toast("先在偏好开启右侧轻点退瞄");return;}
                    q.hidden[k]=!q.hidden[k];
                    if(!q.hidden[k]){panel=q.visible(k,false)?0:1;q.place();
                        if(q.overlaps(k)>=0)toast("按键重叠，请拖动调整");}
                }else if(i==1)choose("按键大小",SIZES,"%",q.size[k],v->q.size[k]=v);
                else if(i==2)choose("感应范围",SIZES,"%",q.area[k],v->q.area[k]=v);
                else if(i==3)choose("不透明度",ALPHAS,"%",q.alpha[k],v->q.alpha[k]=v);
                else if(i==4){q.nx[k]=q.ny[k]=-1;q.place();}
                invalidate();
            });
        }
        void topChoice(){
            list("左上近战键 · 顶部留白",new String[]{(q.compactTop?"✓  ":"")+"紧凑",(!q.compactTop?"✓  ":"")+"标准"},i->{
                q.compactTop=i==0;q.place();invalidate();
            });
        }
        void heldChoice(){
            list("持物时轻点右侧空白处",new String[]{(!q.project?"✓  ":"")+"尝试收取",(q.project?"✓  ":"")+"投射物体"},i->{
                q.project=i==1;invalidate();
            });
        }
        void longHoldChoice(){
            list("长按交互动作",ACTIONS,i->{q.map[5]=i;q.swipes=true;invalidate();});
        }
        void mapping(){
            String[] directions={"轻点","上滑","下滑","左滑","右滑","长按松开"};
            String[] current=directions.clone();
            for(int i=0;i<current.length;i++)current[i]+="   ·   "+ACTIONS[q.map[i]];
            list("交互键手势",current,i->list(directions[i],ACTIONS,k->{q.map[i]=k;q.swipes=true;invalidate();}));
        }
        String reloadLabel(int mode){
            return mode==RELOAD_HIDE?UiLang.t("隐藏（仍可点）","Invisible (still tappable)"):
                   mode==RELOAD_OFF?UiLang.t("关闭","Disabled"):UiLang.t("显示","Visible");
        }
        void reloadMode(){
            String[] labels=new String[3];
            for(int i=0;i<labels.length;i++)labels[i]=(i==q.standbyMode?"✓  ":"")+reloadLabel(i);
            list(UiLang.t("待机换弹","Standby reload"),labels,i->{q.standbyMode=i;q.place();invalidate();});
        }
        void options(){
            String[] menu={
                dv?"持物时轻点右屏    "+(q.project?"投射":"收取"):"右屏持续开火    "+q.holdMs+" 毫秒",
                "顶部留白    "+(q.compactTop?"紧凑":"标准"),
                "右侧 1/6 轻点退瞄    "+flag(q.edge),
                "疾跑时自动退瞄    "+flag(q.autoDisarm),
                "交互后自动退瞄    "+flag(q.interactionDisarm),
                "念力收取后自动退瞄    "+flag(q.kinesisDisarm),
                "RIG 原地长按指路    "+flag(q.rigLocator),
                "独立指路键    "+flag(q.navAlways),
                "常驻暂停键    "+flag(q.pauseAlways),
                "触觉反馈    "+flag(q.haptic),
                "交互键    "+(q.swipes?"轻点与滑动":"按住交互"),
                "长按交互    "+ACTIONS[q.map[5]],
                "交互键手势  ›","导入此方案的 JSON…","导出当前配置…","还原此方案的默认值",UiLang.t("社区按键方案…","Community controls…"),
                UiLang.t("待机换弹","Standby reload")+"    "+reloadLabel(q.standbyMode),
                UiLang.t("独立回正键","Separate recenter button")+"    "+flag(q.recenterButton),
                UiLang.t("独立起飞／降落键","Separate take-off / land button")+"    "+flag(q.gravityButton),
                UiLang.t("飞行上下滑回正／着地","Flight vertical swipes recenter / land")+"    "+flag(q.flightVertical)
            };
            list(q.title()+"  ·  偏好",menu,at->{
                switch(at){
                    case 0:heldChoice();return;
                    case 1:topChoice();return;
                    case 2:q.edge=!q.edge;if(!q.edge)q.hidden[AIM]=false;break;
                    case 3:q.autoDisarm=!q.autoDisarm;break;
                    case 4:q.interactionDisarm=!q.interactionDisarm;break;
                    case 5:q.kinesisDisarm=!q.kinesisDisarm;break;
                    case 6:
                        q.rigLocator=!q.rigLocator;invalidate();
                        toast((q.rigLocator?"原地长按松手指路，拖动换枪":"长按 RIG 指路已关闭")+"，保存后生效");
                        return;
                    case 7:q.navAlways=!q.navAlways;q.hidden[NAV]=false;break;
                    case 8:q.pauseAlways=!q.pauseAlways;q.hidden[PAUSE]=false;break;
                    case 9:q.haptic=!q.haptic;break;
                    case 10:q.swipes=!q.swipes;break;
                    case 11:longHoldChoice();return;
                    case 12:mapping();return;
                    case 13:document(false);return;
                    case 14:document(true);return;
                    case 15:setDraft(SomProfiles.factory(getContext(),dv));panel=0;break;
                    case 16:LauncherGitHub.community(SomEditor.this,dv,value->{
                        setDraft(value);toast(UiLang.t("已导入预览，点保存后生效","Preview loaded. Tap Save to apply."));
                    },()->document(false));return;
                    case 17:reloadMode();return;
                    case 18:q.recenterButton=!q.recenterButton;break;
                    case 19:q.gravityButton=!q.gravityButton;break;
                    case 20:q.flightVertical=!q.flightVertical;break;
                }
                q.place();invalidate();if(at<11)toast(menu[at].split("    ")[0]+" 已修改，保存后生效");
            });
        }
        void action(int k){
            if(k<=1){panel=k;swapTools=false;}
            else if(k==2)keys();
            else if(k==3)options();
            else if(k==4)finish();
            else if(k==5){
                for(int j=0;j<COUNT;j++)if(q.overlaps(j)>=0){
                    panel=q.visible(j,false)?0:1;toast(q.name(j)+"位置重叠，请调整");return;}
                if(SomProfiles.save(getContext(),q)){toast(q.title()+" 配置已保存");finish();}
                else toast("未能保存配置");
            }
        }
        void undo(){if(grab>=0){q.nx[grab]=ox;q.ny[grab]=oy;q.place();}}
        @Override public boolean onTouchEvent(MotionEvent e){
            if(!isEnabled())return true;
            int type=e.getActionMasked(),idx=e.getActionIndex();
            if(type==MotionEvent.ACTION_CANCEL){undo();id=grab=control=-1;invalidate();return true;}
            if(type==MotionEvent.ACTION_DOWN){
                id=e.getPointerId(0);float x=e.getX(),y=e.getY();
                startX=x;startY=y;moved=false;grab=-1;control=tool(x,y);
                if(control<0)for(int k=0;k<COUNT;k++)if(show(k)&&q.in(k,x,y)){
                    grab=k;dx=q.x[k]-x;dy=q.y[k]-y;ox=q.nx[k];oy=q.ny[k];break;
                }
                if(control<0&&grab<0&&Math.abs(x-q.w/2)<2.1f*q.u&&Math.abs(y-(q.t+.56f*q.u))<.54f*q.u)control=6;
            }else if(type==MotionEvent.ACTION_MOVE&&grab>=0){
                int j=e.findPointerIndex(id);
                if(j>=0){
                    if(Math.hypot(e.getX(j)-startX,e.getY(j)-startY)>.10f*q.u)moved=true;
                    if(moved)q.change(grab,e.getX(j)+dx,e.getY(j)+dy);
                }
            }else if((type==MotionEvent.ACTION_UP||type==MotionEvent.ACTION_POINTER_UP)&&e.getPointerId(idx)==id){
                if(grab>=0&&!moved)key(grab);
                else if(grab>=0&&q.overlaps(grab)>=0){
                    undo();Toast.makeText(getContext(),"按键重叠，已回到原位",Toast.LENGTH_SHORT).show();
                }else if(grab>=0&&tool(q.x[grab],q.y[grab])>=0)swapTools=!swapTools;
                else if(control==6&&Math.hypot(e.getX(idx)-startX,e.getY(idx)-startY)<.24f*q.u)swapTools=!swapTools;
                else if(control>=0&&control==tool(e.getX(idx),e.getY(idx)))action(control);
                id=grab=control=-1;
            }
            invalidate();return true;
        }
    }
}
