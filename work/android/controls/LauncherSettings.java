package io.github.ds2port;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.Dialog;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.widget.*;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;

/** The same schema drives the quick page, complete list, patch page and native launch snapshot. */
final class LauncherSettings {
    private static final int BG=0xff09151c, TILE=0xff122732, EDGE=0xff25424e,
        TEXT=0xffedf6f9, MUTED=0xffabc2cc, ACCENT=0xff70e1e6;
    private static final int MATCH=-1,WRAP=-2;
    private final Activity app;
    private static final String PROJECT_URL="https://github.com/SomJsA/DeadSpace2-PC2ARM64";
    private final SharedPreferences store;
    private final JSONObject spec;
    private final ArrayList<Field> items=new ArrayList<>();
    private final TextView summary;
    private static String asset(Context app,String file) {
        try(InputStream in=app.getAssets().open(file);ByteArrayOutputStream bytes=new ByteArrayOutputStream()){
            byte[] buf=new byte[8192];int n;
            while((n=in.read(buf))>0)bytes.write(buf,0,n);
            return bytes.toString(StandardCharsets.UTF_8.name());
        }catch(Exception ex){throw new IllegalStateException(file,ex);}
    }
    static final class Field {
        final String id,title,note,section;
        final int[] values;
        final String[] labels;
        final boolean quick,patch;
        final int initial;
        int index;
        Field(JSONObject o,SharedPreferences prefs) throws Exception {
            id=o.getString("id"); title=o.getString("title");note=o.getString("note");section=o.getString("section");
            quick=o.getBoolean("quick");patch=o.getBoolean("marker");
            JSONArray a=o.getJSONArray("values"),b=o.getJSONArray("labels");
            values=new int[a.length()];labels=new String[a.length()];int d=-1;
            for(int i=0;i<values.length;i++){
                labels[i]=b.getString(i);values[i]=a.getInt(i);
                if(values[i]==o.getInt("default"))d=i;
            }
            if(d<0)throw new IllegalArgumentException(id);
            initial=d;read(prefs);
        }
        void read(SharedPreferences p){
            index=initial;
            Object saved=p.getAll().get(id);
            // Legacy releases serialized the old default on every save.
            if(id.equals("mode")&&!p.contains("layout39")&&Integer.valueOf(0).equals(saved))return;
            for(int j=0;j<values.length;j++)if(Integer.valueOf(values[j]).equals(saved))index=j;
        }
        int value(){return values[index];}
        String label(){return labels[index];}
        String displayTitle(){return UiLang.title(id,title);}
        String displayNote(){return UiLang.note(id,note);}
        String displaySection(){return UiLang.section(section);}
        String displayLabel(){return UiLang.label(id,index,label());}
        String[] displayLabels(){return UiLang.labels(id,labels);}
    }
    LauncherSettings(Activity app){
        this.app=app;store=app.getSharedPreferences("ds2.launcher.34",Context.MODE_PRIVATE);
        try{
            spec=new JSONObject(asset(app,"ds2-settings.json"));
            JSONArray rows=spec.getJSONArray("items");
            for(int i=0;i<rows.length();i++)items.add(new Field(rows.getJSONObject(i),store));
        }catch(Exception e){throw new IllegalStateException("启动器设置损坏",e);}
        migrateAimSensitivity();
        summary=text("",13,ACCENT,false);refresh();
    }
    /** Move the old per-layout aim value to the common launcher setting once. */
    private void migrateAimSensitivity(){
        Field aim=null;
        for(Field f:items)if("aimSensitivity".equals(f.id)){aim=f;break;}
        if(aim==null||store.contains("aimSensitivity"))return;
        int selected=100;
        try{
            int mode=value("mode");
            if(SomProfiles.supports(mode))selected=SomProfiles.load(app,mode==SomProfiles.DV).aimSpeed;
        }catch(Exception ignored){}
        for(int i=0;i<aim.values.length;i++)if(aim.values[i]==selected){aim.index=i;break;}
        store.edit().putInt("aimSensitivity",aim.value()).apply();
    }
    int value(String key){for(Field f:items)if(key.equals(f.id))return f.value();throw new IllegalArgumentException(key);}
    private Field findField(String key){for(Field f:items)if(key.equals(f.id))return f;throw new IllegalArgumentException(key);}
    int[] snapshot(int cap){
        // aimSensitivity and stateOverlay are Java-side options.  The
        // native R34 settings ABI predates both fields and requires its exact
        // fixed-length snapshot.  Passing either one shifts the following
        // values and makes nativeSettings reject the whole launch.
        int count=0;for(Field f:items)
            if(!"aimSensitivity".equals(f.id)&&!"stateOverlay".equals(f.id))count++;
        int[] v=new int[count];int at=0;
        for(Field f:items){
            if("aimSensitivity".equals(f.id)||"stateOverlay".equals(f.id))continue;
            // The native ABI only knows the SomPad family (3). Profile 4 lives entirely in Java.
            // The native R34 ABI still validates its legacy sensitivity choices
            // at 50..200.  High touch values are applied by SomPad in Java, so
            // keep the native snapshot inside that ABI range instead of making
            // a 300%+ launcher choice reject the entire launch.
            int value=f.value();
            if("sensitivity".equals(f.id))value=Math.min(200,value);
            v[at++]="fps".equals(f.id)?cap:"mode".equals(f.id)&&value==SomProfiles.DV?SomProfiles.SOM:
                "mode".equals(f.id)&&value==GamepadState.MODE?2:value;
        }
        return v;
    }
    void patch(ContentPacks p){
        p.anisotropy=value("af");p.invertABXY=value("abxy")==1;
        p.skipIntro=value("skip")==1;p.fixInputHistory=value("history")==1;
    }
    static void safeArea(Window win,View view){
        if(android.os.Build.VERSION.SDK_INT<30){view.setFitsSystemWindows(true);return;}
        win.setDecorFitsSystemWindows(false);
        view.setOnApplyWindowInsetsListener((v,wi)->{
            android.graphics.Insets inset=wi.getInsets(android.view.WindowInsets.Type.systemBars()|android.view.WindowInsets.Type.displayCutout());
            v.setPadding(inset.left,inset.top,inset.right,inset.bottom);
            return android.view.WindowInsets.CONSUMED;
        });
        view.requestApplyInsets();
    }
    private int dp(int n){return Math.round(n*app.getResources().getDisplayMetrics().density);}
    private LinearLayout box(boolean row){
        LinearLayout b=new LinearLayout(app);b.setOrientation(row?LinearLayout.HORIZONTAL:LinearLayout.VERTICAL);
        if(row)b.setGravity(Gravity.CENTER_VERTICAL);return b;
    }
    private TextView text(String s,float size,int color,boolean bold){
        TextView t=new TextView(app);t.setText(s);t.setTextColor(color);t.setTextSize(size);
        if(bold)t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setIncludeFontPadding(false);t.setLineSpacing(dp(2),1);return t;
    }
    private GradientDrawable tile(int fill,int edge){
        GradientDrawable d=new GradientDrawable();d.setColor(fill);d.setCornerRadius(dp(11));
        d.setStroke(dp(1),edge);return d;
    }
    private void line(LinearLayout b,View v,int gap){
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(MATCH,WRAP);
        p.topMargin=dp(gap);b.addView(v,p);
    }
    private void flex(LinearLayout b,View v,float weight,int gap){
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,WRAP,weight);
        p.leftMargin=dp(gap);b.addView(v,p);
    }
    private Button button(String title,Runnable action,boolean hot){
        Button b=new Button(app);b.setAllCaps(false);b.setText(title);b.setTextSize(14);
        b.setTypeface(Typeface.DEFAULT_BOLD);b.setTextColor(hot?BG:ACCENT);
        b.setMinWidth(0);b.setMinimumWidth(0);b.setMinHeight(dp(46));b.setMinimumHeight(dp(46));
        b.setPadding(dp(6),dp(9),dp(6),dp(9));b.setBackground(tile(hot?ACCENT:TILE,hot?ACCENT:EDGE));
        b.setOnClickListener(v->action.run());return b;
    }
    private void openUrl(String url){
        try{app.startActivity(new Intent(Intent.ACTION_VIEW,android.net.Uri.parse(url)));}
        catch(Exception e){Toast.makeText(app,UiLang.t("没有可用的浏览器","No browser available"),Toast.LENGTH_SHORT).show();}
    }
    private String versionName(){
        try{return app.getPackageManager().getPackageInfo(app.getPackageName(),0).versionName;}
        catch(Exception e){return "Android / ARM64";}
    }
    private void refresh(){
        StringBuilder s=new StringBuilder();
        for(Field f:items)if(f.quick){if(s.length()>0)s.append("  ·  ");s.append(f.displayLabel());}
        if(value("supersample")>100)for(Field f:items)if(f.id.equals("supersample"))s.append("  ·  ").append(UiLang.t("超采样 ","Supersampling ")).append(f.displayLabel());
        if(value("sharpen")>0)for(Field f:items)if(f.id.equals("sharpen"))s.append("  ·  ").append(f.displayLabel()).append(UiLang.t("锐化"," sharpening"));
        summary.setText(s);
    }
    void addTo(LinearLayout root,Runnable updated){
        LinearLayout row=box(true);
        flex(row,button("游戏设置",()->new Panel(0,updated).show(),false),1,0);
        flex(row,button("Marker Patch",()->new Panel(1,updated).show(),false),1.4f,6);
        flex(row,button("关于",()->new Panel(2,updated).show(),false),.72f,6);
        line(root,row,11);summary.setPadding(dp(2),dp(2),dp(2),dp(10));line(root,summary,10);
    }
    final class Panel extends Dialog {
        int page;
        final Runnable updated;
        LinearLayout body;
        Panel(int mode,Runnable cb){super(app,android.R.style.Theme_Material_NoActionBar);page=mode;updated=cb;}
        @Override public void onCreate(Bundle state){
            super.onCreate(state);
            for(Field f:items)f.read(store);
            Window w=getWindow();w.setStatusBarColor(BG);w.setNavigationBarColor(BG);w.setBackgroundDrawableResource(android.R.color.transparent);
            build();
        }
        @Override public void onBackPressed(){
            if(page>=3){page=page==4?2:0;build();}else dismiss();
        }
        @Override public void dismiss(){for(Field f:items)f.read(store);super.dismiss();}
        void done(){
            SharedPreferences.Editor edit=store.edit().putBoolean("layout39",true);
            for(Field f:items)edit.putInt(f.id,f.value());
            if(!edit.commit()){Toast.makeText(app,"保存失败，请检查空间",Toast.LENGTH_LONG).show();return;}
            refresh();dismiss();updated.run();
        }
        void title(String line){TextView t=text(line,14,ACCENT,true);t.setPadding(dp(2),dp(10),0,0);line(body,t,9);}
        void paragraph(String s){
            TextView t=text(s,14,MUTED,false);t.setPadding(dp(3),dp(2),dp(3),dp(2));line(body,t,8);
        }
        void logo(){
            try(InputStream in=app.getAssets().open("MarkerPatch_Logo.png")){
                ImageView v=new ImageView(app);v.setImageBitmap(android.graphics.BitmapFactory.decodeStream(in));
                v.setScaleType(ImageView.ScaleType.FIT_CENTER);v.setContentDescription("Marker Patch");
                body.addView(v,new LinearLayout.LayoutParams(MATCH,dp(112)));
            }catch(java.io.IOException e){throw new IllegalStateException(e);}
        }
        void field(Field f){
            LinearLayout row=box(true),copy=box(false);row.setMinimumHeight(dp(56));
            row.setBackground(tile(TILE,EDGE));row.setPadding(dp(15),dp(12),dp(14),dp(12));
            line(copy,text(f.displayTitle(),16,TEXT,true),0);
            if(!f.displayNote().isEmpty())line(copy,text(f.displayNote(),12,MUTED,false),5);
            flex(row,copy,1,0);
            row.setContentDescription(f.displayTitle()+"　"+f.displayLabel());
            if(f.labels.length==2 && "关".equals(f.labels[0]) && "开".equals(f.labels[1])){
                android.widget.Switch toggle=new android.widget.Switch(app);
                toggle.setThumbTintList(android.content.res.ColorStateList.valueOf(ACCENT));
                toggle.setChecked(f.index==1);toggle.setClickable(false);toggle.setFocusable(false);
                toggle.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);row.addView(toggle);
                row.setOnClickListener(v->{f.index=1-f.index;toggle.setChecked(f.index==1);row.setContentDescription(f.displayTitle()+"　"+f.displayLabel());});
            }else{
                TextView current=text(f.displayLabel()+"  ›",14,ACCENT,true);current.setGravity(Gravity.END);
                current.setPadding(dp(12),0,0,0);row.addView(current);
                row.setOnClickListener(v->new AlertDialog.Builder(app,android.R.style.Theme_Material_Dialog_Alert)
                    .setTitle(f.displayTitle()).setSingleChoiceItems(f.displayLabels(),f.index,(d,k)->{
                        f.index=k;
                        if(f.id.equals("mode")&&page==0){d.dismiss();build();return;}
                        current.setText(f.displayLabel()+"  ›");row.setContentDescription(f.displayTitle()+"　"+f.displayLabel());d.dismiss();
                    }).setNegativeButton("取消",null).show());
            }
            row.setFocusable(true);line(body,row,7);
        }
        void englishInstructions(boolean dv){
            title(dv?"DV Compact · three-finger scheme":"SomJs Compact · two-finger scheme");
            paragraph("Push on the left half for slow walking, push farther for sprinting. Swipe on the right half to turn the camera. Tap empty right-side space to aim. Backward and side movement keep aim. Forward movement while using the right side, firing or holding an object keeps aim until a fresh forward sprint releases it.");
            if(dv){
                paragraph("Tap the upper-left melee area for a punch and swipe down for stomp. While aiming, the upper-left press fires immediately and can be held for automatic fire. Tap empty right-side space for kinesis. While holding an object, the default right-side tap attempts to take it, while the upper-left action throws it.");
                paragraph("Tap the far-right sixth of the screen to release aim or drop a held object. Swipes from elsewhere remain camera movement. Weapon switching and alternate fire keep their own buttons and can be held.");
            }else{
                paragraph("After aiming with the right half, tap fire. Hold it for continuous fire and tap release-aim to lower the weapon. Swipe up in the upper-left arrow area for melee and down for stomp. Return to the center to cancel. The preference for right-side tap release-aim and the continuous-fire delay are optional.");
            }
            title("Interaction and supplies");
            paragraph("The default interaction is a tap. Swipe up for inventory, down for stomp, left for healing and right for stasis. Hold to preview the directions and return to the center to cancel. In Edit controls → Interaction gestures, the tap, four directions and release action can be assigned separately, such as reload on down-swipe. Hold-interaction is an optional preference.");
            paragraph("The held-object preference chooses whether a right-side tap throws or attempts to take the object. The melee button can reserve more top padding, while Compact shortens the default spacing.");
            title("RIG and locator");
            paragraph("The default RIG action is a fan selector when you drag inward from the collapsed button. Tap RIG to open weapons and inventory while the game continues. With stationary RIG hold enabled, hold and release to start navigation. Drag inward to switch weapons, even after the hold threshold. DV enables this by default. You can also tap Locator. Tap an equipment card to switch weapons, with reserve ammunition shown.");
            paragraph("In zero gravity, hold and release Interact to take off or land. The default cross sends melee up, reload left, stasis right and stomp down. Enable the vertical-swipes option to use Recenter and Land on the upper and lower arms. Each separate bottom button can be hidden. Hold the locator button and drag inward to choose a task, save station, workbench or shop target.");
            title("Aim and supplies");
            paragraph("Weapon switching and alternate fire use the dedicated controls. Tap the ammunition number on a weapon to reload. Standby reload has Visible, Invisible (still tappable) and Disabled modes. When the kinesis button is shown, tap it to pick up or release. Tap the highlighted pentagon on the back to use stasis. With empty energy, the meter tap attempts an energy pack. Tap another body area to use a med pack.");
            title("Inventory and facilities");
            paragraph("When a cyan interaction marker appears near a target, tap the marker or the center interaction prompt. Dragging still controls movement or the camera. Use the interaction button when no marker is available or when a struggle is required.");
            paragraph("Tap an inventory cell, then choose Action and follow the game command. Shop tabs switch between shop, inventory and safe. Single tap previews an item, double tap on the same item requests a purchase and the confirmation must be selected separately. At a workbench, select equipment and choose Inspect. Tapping a node only moves the highlight. The current reason is shown for occupied, disconnected or unaffordable nodes. Horizontal drag changes pages and vertical drag scrolls long lists.");
        }
        final class GuideDiagram extends View {
            final boolean dv; final int kind; final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
            GuideDiagram(Context c,boolean useDv,int scene){super(c);dv=useDv;kind=scene;setLayerType(View.LAYER_TYPE_SOFTWARE,null);}
            void label(Canvas c,String s,float x,float y,float size,int color){p.setStyle(Paint.Style.FILL);p.setColor(color);p.setTextSize(dp((int)size));c.drawText(s,dp((int)x),dp((int)y),p);}
            void button(Canvas c,String s,float x,float y,float r){p.setStyle(Paint.Style.FILL);p.setColor(0xff12333d);c.drawCircle(dp((int)x),dp((int)y),dp((int)r),p);p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(dp(1));p.setColor(0xff70e1e6);c.drawCircle(dp((int)x),dp((int)y),dp((int)r),p);p.setStyle(Paint.Style.FILL);p.setTextAlign(Paint.Align.CENTER);label(c,s,x,y+4,11,0xffeffdff);p.setTextAlign(Paint.Align.LEFT);}
            @Override protected void onDraw(Canvas c){
                super.onDraw(c);float w=getWidth()/getResources().getDisplayMetrics().density;
                p.setStyle(Paint.Style.FILL);p.setColor(0xff06141b);c.drawRoundRect(dp(4),dp(4),getWidth()-dp(4),getHeight()-dp(4),dp(12),dp(12),p);
                p.setColor(0xff102a33);c.drawRect(dp(16),dp(28),getWidth()-dp(16),getHeight()-dp(20),p);
                p.setColor(0xff53636a);c.drawRoundRect(dp(78),dp(64),dp(116),dp(142),dp(8),dp(8),p);
                p.setColor(0xff1d4850);c.drawCircle(dp(97),dp(76),dp(8),p);
                if(kind==0){
                    button(c,"RIG",w-54,48,22);button(c,dv?"瞄准":"开火",w-70,135,24);button(c,"交互",w-38,94,22);button(c,"指路",w-112,42,21);button(c,"↑拳",36,48,20);button(c,"↓踩",36,102,20);
                    label(c,"左半屏移动",20,164,11,0xffb4ccd2);label(c,"右半屏滑动转视角",w-196,164,11,0xffb4ccd2);
                }else if(kind==1){
                    button(c,"RIG",w-54,42,22);button(c,"回正",w-110,142,22);button(c,"起飞/降落",w-35,142,30);label(c,"S5 = 1",26,50,13,0xff70e1e6);label(c,"方向由左半屏拖动",20,164,11,0xffb4ccd2);
                }else{
                    p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(dp(3));p.setColor(0xff70e1e6);c.drawCircle(dp(98),dp(104),dp(18),p);p.setStyle(Paint.Style.FILL);label(c,"交互角标",120,106,12,0xffeffdff);button(c,"交互",w-48,106,24);label(c,"靠近后点角标，不必先按实体按钮",24,164,11,0xffb4ccd2);
                }
            }
        }
        void guideDiagram(boolean dv,int kind,String caption){
            GuideDiagram v=new GuideDiagram(app,dv,kind);v.setContentDescription(caption);
            body.addView(v,new LinearLayout.LayoutParams(MATCH,dp(190)));paragraph(caption);
        }
        void compactGuide(boolean dv){
            title(dv?"DV机的小巧思  ·  三指":"SomJs小巧思  ·  双指");
            paragraph(UiLang.t("先记住三件事：左半屏负责移动，右半屏负责瞄准和转视角，RIG 负责装备与指路。按钮可以在编辑器里拖动，下面的图只说明默认位置。", "Remember three things: move on the left, aim and look on the right, and use RIG for equipment and navigation. Buttons can be moved in the editor. The diagrams show the default layout."));
            title(UiLang.t("地面状态","Ground state"));
            guideDiagram(dv,0,UiLang.t("左半屏轻推慢走，推远疾跑。右半屏滑动转视角，点空白处进入瞄准。后退和侧移不会主动收枪。", "Push on the left for walking and sprinting. Swipe on the right to look, and tap empty space to aim. Backward and side movement do not lower the weapon."));
            title(UiLang.t("RIG 与换枪","RIG and weapons"));
            guideDiagram(dv,2,UiLang.t("收起状态从 RIG 向内拖动打开扇形换枪。轻点 RIG 展开层，点装备卡切换武器。启用「RIG 原地长按指路」后，按住不动并松手即可指路，拖动仍换枪。DV 默认开启，SomJs 默认关闭。也可展开后点指路。", "Drag inward from collapsed RIG for the fan weapon selector. Tap RIG to open the layer and tap an equipment card to switch weapons. Hold RIG still and release for Locator when enabled. DV enables it by default. SomJs leaves it off. You can also open RIG and tap Locator."));
            title(UiLang.t("无重力状态","Zero-G state"));
            guideDiagram(dv,1,UiLang.t("飞行时交互为十字布局，上出拳、左换弹、右静滞、下踩踏，长按中心起飞或降落。可关闭底部两个独立键，也可把上下滑改为回正和着地。", "In flight, the interaction cross maps up to melee, left to reload, right to stasis and down to stomp. Hold and release the center to take off or land. The bottom buttons can be turned off independently. An option restores Recenter and Land to vertical swipes."));
            title(UiLang.t("交互、商店和工作台","Interaction, shops and workbenches"));
            guideDiagram(dv,2,UiLang.t("靠近门、商店、工作台或掉落物，看到青色角标后直接点角标。商店单点查看，快速双击同一商品打开购买确认。工作台点装备，再点节点查看或升级。", "Approach a door, shop, workbench or pickup and tap the cyan marker. Tap once to inspect an item. Double-tap the same item quickly to open the purchase confirmation. At a workbench, tap equipment and then a node to inspect or upgrade."));
            title(UiLang.t("手势和开关","Gestures and switches"));
            paragraph(UiLang.t("左上区域上滑出拳，下滑踩踏。交互键的四个方向和长按动作可在「编辑按键 → 偏好」重新分配。两个小巧思默认把交互键长按设为起飞/落地，在无重力状态可直接使用。交互后自动退瞄、念力收取后自动退瞄、疾跑时自动退瞄都可以单独关闭。", "Swipe up in the upper-left area to punch and down to stomp. Reassign the four interaction directions and the hold action in Edit controls → Preferences. Both compact schemes default the interaction hold to take-off/landing, which works directly in zero-G. Auto-disarm after interaction, after kinesis pickup and during sprint can each be disabled."));
            paragraph(UiLang.t("需要报告问题时，才在「全部设置项 → 调试」打开状态诊断悬浮窗。普通游玩默认关闭。", "Enable the state diagnostic overlay under All settings → Debug only when collecting a report. It is off during normal play."));
        }
        void build(){
            LinearLayout wrap=box(false),top=box(true);
            wrap.setBackgroundColor(BG);
            int x=dp(15);top.setPadding(x,dp(10),x,dp(7));top.setBackgroundColor(0xff0b1b24);
            Button back=button(page>=3?UiLang.t("返回","Back"):page==2?UiLang.t("关闭","Close"):UiLang.t("取消","Cancel"),this::onBackPressed,false);
            top.addView(back,new LinearLayout.LayoutParams(dp(62),WRAP));
            TextView title=text((UiLang.english()?new String[]{"Game settings","Marker Patch","About","All settings","Licenses","Control scheme guide"}:new String[]{"游戏设置","Marker Patch","关于","全部设置项","许可文本","小巧思操作说明"})[page],18,TEXT,true);
            title.setGravity(Gravity.CENTER);flex(top,title,1,0);
            top.addView((page==2||page>=4)?new View(app):button(UiLang.t("保存","Save"),this::done,true),new LinearLayout.LayoutParams(dp(62),(page==2||page>=4)?dp(1):WRAP));
            wrap.addView(top);ScrollView scroll=new ScrollView(app);
            wrap.addView(scroll,new LinearLayout.LayoutParams(MATCH,0,1));
            body=box(false);body.setPadding(x,dp(11),x,dp(30));scroll.addView(body);
            if(page==1||page==2){
                logo();
                if(page==2)title(UiLang.t("Android   /   ARM64   ·   "+versionName(),"Android   /   ARM64   ·   "+versionName()));
                else title("集成与依赖");
                paragraph(spec.optString("patch"));paragraph(spec.optString("intro"));paragraph(spec.optString("android"));
            }
            if(page==5){
                compactGuide(value("mode")==SomProfiles.DV);
            }else if(page==4){
                TextView t=text(asset(app,"Notices.txt"),12,MUTED,false);t.setTextIsSelectable(true);line(body,t,0);
            }else if(page==2){
                title("软件依赖与致谢");
                JSONArray parts=spec.optJSONArray("parts");
                for(int i=0;i<parts.length();i++)paragraph(parts.optString(i));
                title(UiLang.t("项目与开发者","Project and developer"));
                paragraph(UiLang.t("开发者之一：SomJs\n项目地址："+PROJECT_URL,"Developer: SomJs\nProject: "+PROJECT_URL));
                line(body,button(UiLang.t("打开项目地址","Open project"),()->openUrl(PROJECT_URL),false),8);
                line(body,button(UiLang.t("检查更新","Check for updates"),()->LauncherGitHub.check(app,versionName()),false),8);
                line(body,button("查看许可文本",()->{page=4;build();},false),17);
            }else{
                if(page==0){
                    paragraph(UiLang.t("启动器设置会覆盖游戏内对应选项。小巧思只保存触控布局和方案动作。保存后重新启动游戏即可应用。\n瞄准灵敏度与视角灵敏度分开调整，无重力沿用视角灵敏度，所有触控方案使用这里的通用值。", "Launcher settings override the matching in-game options. Compact schemes save only touch layout and scheme actions. Restart the game after saving. Look and aim sensitivity are separate and shared by both touch schemes. Zero-G uses look sensitivity."));
                    title(UiLang.section("操控"));
                    field(LauncherSettings.this.findField("mode"));
                    int mode=value("mode");
                    paragraph(mode==GamepadState.MODE
                        ?UiLang.t("纯手柄不显示触控按键。请先连接手柄。两秒内连续返回两次可回到启动器，未保存的进度会丢失。", "Pure gamepad hides touch controls. Connect a controller first. Press Back twice within two seconds to return to the launcher. Unsaved progress is lost.")
                        :UiLang.t("手柄操作时自动隐藏触控按键，断开后恢复。游戏中连续返回两次回到启动器。", "A connected controller hides touch controls and restores them when disconnected. Press Back twice in the game to return to the launcher."));
                    title(UiLang.t("详细设置","Detailed settings"));
                    field(LauncherSettings.this.findField("sensitivity"));
                    field(LauncherSettings.this.findField("aimSensitivity"));
                    field(LauncherSettings.this.findField("opacity"));
                    line(body,button(UiLang.t("全部设置项  ›","All settings  ›"),()->{page=3;build();},false),10);
                    title(UiLang.t("小巧思方案","Compact schemes"));
                    line(body,button(UiLang.t("SomJs小巧思  ·  编辑按键  ›","SomJs Compact  ·  Edit controls  ›"),()->app.startActivity(
                        new android.content.Intent(app,SomEditor.class).putExtra("mode",SomProfiles.SOM)),false),8);
                    line(body,button(UiLang.t("DV机小巧思  ·  编辑按键  ›","DV Compact  ·  Edit controls  ›"),()->app.startActivity(
                        new android.content.Intent(app,SomEditor.class).putExtra("mode",SomProfiles.DV)),false),8);
                    line(body,button(UiLang.t("小巧思操作说明","Control scheme guide"),()->{page=5;build();},false),8);
                    paragraph(UiLang.t("两个小巧思分别保存按键位置、显示、手势和方案动作。导入导出位于各自编辑器的偏好菜单。瞄准灵敏度已在详细设置中统一调整。", "Each compact scheme keeps its own positions, visibility, gestures and actions. Import and export are in that scheme's Preferences menu. Aim sensitivity is shared from Detailed settings."));
                    title(UiLang.section("显示"));
                    for(Field f:items)if(f.displaySection().equals(UiLang.section("显示")))field(f);
                    title(UiLang.section("图像细节"));
                    for(Field f:items)if(f.displaySection().equals(UiLang.section("图像细节")))field(f);
                    title(UiLang.section("声音与字幕"));
                    for(Field f:items)if(f.displaySection().equals(UiLang.section("声音与字幕")))field(f);
                }else{
                    JSONArray groups=spec.optJSONArray("groups");
                    for(int i=0;i<groups.length();i++){
                        String name=groups.optString(i);boolean started=false;
                        for(Field f:items)if(f.displaySection().equals(UiLang.section(name))&&(page!=1||f.patch)){
                            if(!started){title(name);started=true;}field(f);
                        }
                    }
                    line(body,button(page==1?"恢复补丁默认值":"恢复全部默认值",()->{
                        for(Field f:items)if(page!=1||f.patch)f.index=f.initial;
                        build();
                    },false),18);
                }
                paragraph(UiLang.t("保存后在下次启动游戏时应用。游戏内设置不会保存到启动器。", "Save to apply on the next game launch. Changes made inside the game are not copied back to the launcher."));
            }
            setContentView(wrap);safeArea(getWindow(),wrap);
        }
    }
}
