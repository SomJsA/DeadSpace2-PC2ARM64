package io.github.ds2port;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.Dialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Color;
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
        // aimSensitivity, zeroSensitivity and stateOverlay are Java-side options.  The
        // native R34 settings ABI predates both fields and requires its exact
        // fixed-length snapshot.  Passing either one shifts the following
        // values and makes nativeSettings reject the whole launch.
        int count=0;for(Field f:items)
            if(!"aimSensitivity".equals(f.id)&&!"zeroSensitivity".equals(f.id)&&!"stateOverlay".equals(f.id))count++;
        int[] v=new int[count];int at=0;
        for(Field f:items){
            if("aimSensitivity".equals(f.id)||"zeroSensitivity".equals(f.id)||"stateOverlay".equals(f.id))continue;
            // The native ABI only knows the SomPad family (3). Profile 4 lives entirely in Java.
            v[at++]="fps".equals(f.id)?cap:"mode".equals(f.id)&&f.value()==SomProfiles.DV?SomProfiles.SOM:
                "mode".equals(f.id)&&f.value()==GamepadState.MODE?2:f.value();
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
            paragraph("The default RIG action is a fan selector when you drag inward from the collapsed button. Tap RIG to open weapons and inventory while the game continues. Inside the expanded layer, hold RIG or tap Locator to start navigation. Tap an equipment card to switch weapons, with reserve ammunition shown.");
            paragraph("In zero gravity, use the bottom Take-off/landing action inside the expanded RIG layer. It sends the original L3 transition. Hold the locator button and drag inward to choose a task, save station, workbench or shop target.");
            title("Aim and supplies");
            paragraph("Weapon switching and alternate fire use the dedicated controls. Tap the ammunition number on a weapon to reload. When the kinesis button is shown, tap it to pick up or release. Tap the highlighted pentagon on the back to use stasis. With empty energy, the meter tap attempts an energy pack. Tap another body area to use a med pack.");
            title("Inventory and facilities");
            paragraph("When a cyan interaction marker appears near a target, tap the marker or the center interaction prompt. Dragging still controls movement or the camera. Use the interaction button when no marker is available or when a struggle is required.");
            paragraph("Tap an inventory cell, then choose Action and follow the game command. Shop tabs switch between shop, inventory and safe. Single tap previews an item, double tap on the same item requests a purchase and the confirmation must be selected separately. At a workbench, select equipment and choose Inspect. Tapping a node only moves the highlight. The current reason is shown for occupied, disconnected or unaffordable nodes. Horizontal drag changes pages and vertical drag scrolls long lists.");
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
                if(page==2)title(UiLang.t("Android   /   ARM64   ·   0.2.38","Android   /   ARM64   ·   0.2.38"));
                else title("集成与依赖");
                paragraph(spec.optString("patch"));paragraph(spec.optString("intro"));paragraph(spec.optString("android"));
            }
            if(page==5){
                boolean dv=value("mode")==SomProfiles.DV;
                if(UiLang.english()) englishInstructions(dv); else {
                title(dv?"DV机的小巧思  ·  三指":"SomJs小巧思  ·  双指");
                paragraph("左半屏轻推慢走，推远疾跑。右半屏滑动转视角，点空白处举枪。后退和侧移保留瞄准。右手操作、开火或念力持物时，向前推也保持瞄准。松开后重新向前推至疾跑才退瞄。偏好里可关闭疾跑自动退瞄。");
                if(dv){
                    paragraph("左上轻点出拳、下滑踩踏。瞄准后左上按下立即开火，按住连射，右手滑动瞄准。点右半屏空白处使用念力。持物时默认点右屏尝试收取，左上投射。");
                    paragraph("在最右侧六分之一区域轻点空白处退瞄或放下物体。从别处滑入或从边缘滑动都只转视角。切换和副模式保留独立键，可长按。");
                }else{
                    paragraph("右半屏瞄准后再点开火，按住持续开火。点退瞄收枪。左上箭头区上滑出拳，下滑踩踏，滑回中心取消。偏好可打开右侧轻点退瞄，调节持续开火的等待时间。");
                }
                title("交互与补给");
                paragraph("默认轻点交互，上滑背包，下滑踩踏，左滑补血，右滑补充或施放静滞。按住查看方向，滑回中心取消。编辑按键时点交互键，选「交互键手势」可分别改轻点、四向和长按，例如下滑换弹。偏好里也可选按住交互。");
                paragraph("在「偏好」中可选持物时轻点右屏投射或收取。点近战键可改顶部留白，紧凑会缩短默认间距。");
                title("RIG 与指路");
                paragraph("「编辑按键 → 偏好 → 长按 RIG 指路」默认开启，两套方案分别保存。收起状态从 RIG 向内拖动是扇形换枪。点开 RIG 后，长按 RIG 或点「指路」开始导航。轻点 RIG 展开武器与背包，游戏继续运行。点装备卡切换，数字含备用弹药。无重力起飞/降落放在展开层底部的独立按钮。"+(dv?"指路和暂停默认常驻。":"指路和暂停默认在展开页。"));
                paragraph("轻点指路查看当前目标，按住向内拖选任务、储存点、工作台或商店。松开后会按游戏原有顺序切换，需要几秒。点结束指路提前收起。");
                title("瞄准和补给");
                paragraph("切换和副模式共用一个键。轻点枪上的弹药数字换弹。显示念力键时，点它可尝试抓取或放下。点背部五边形施放静滞。能量空时点仪表会尝试使用库存中的能量包。轻点身体其他区域使用血包。");
                paragraph("自动定位会受到视角和光照影响。可在按键编辑器中拖动静滞、弹药或补血触点。手动定位后位置固定，轻点按键可恢复位置。按键列表可显示独立开火、换弹或静滞键。");
                title("背包和设施");
                paragraph("靠近目标，出现青色角标时轻点画面中央的交互提示。拖动仍控制移动或视角。没有角标或需要挣脱时用交互键。");
                paragraph("背包点格子后选「操作」，按游戏菜单使用或扔下物品。商店左上方可切换商店、物品栏和保险箱。单点查看商品，双击同一件申请购买，确认框需另点。工作台选装备后点「查看」，轻点节点只定位。已占用、未接通或缺节点时显示原因，点「升级 −1」会申请花费一个节点。未识别时请以游戏提示为准。商店和节点图横拖翻页，商品上下拖动滚动。展开 RIG 点手柄可恢复全套按键。");
                }
            }else if(page==4){
                TextView t=text(asset(app,"Notices.txt"),12,MUTED,false);t.setTextIsSelectable(true);line(body,t,0);
            }else if(page==2){
                title("软件依赖与致谢");
                JSONArray parts=spec.optJSONArray("parts");
                for(int i=0;i<parts.length();i++)paragraph(parts.optString(i));
                line(body,button("查看许可文本",()->{page=4;build();},false),17);
            }else{
                if(page==0){
                    paragraph(UiLang.t("启动器设置会覆盖游戏内对应选项。小巧思只保存触控布局和方案动作。保存后重新启动游戏即可应用。\n瞄准灵敏度与视角灵敏度分开调整，所有触控方案使用这里的通用值。", "Launcher settings override the matching in-game options. Compact schemes save only touch layout and scheme actions. Restart the game after saving. Look, aim and zero-G sensitivity are separate and shared by both touch schemes."));
                    title(UiLang.section("操控"));
                    field(LauncherSettings.this.findField("mode"));
                    int mode=value("mode");
                    paragraph(mode==GamepadState.MODE
                        ?UiLang.t("纯手柄不显示触控按键。请先连接手柄。两秒内连续返回两次可回到启动器，未保存的进度会丢失。", "Pure gamepad hides touch controls. Connect a controller first. Press Back twice within two seconds to return to the launcher. Unsaved progress is lost.")
                        :UiLang.t("手柄操作时自动隐藏触控按键，断开后恢复。游戏中连续返回两次回到启动器。", "A connected controller hides touch controls and restores them when disconnected. Press Back twice in the game to return to the launcher."));
                    title(UiLang.t("详细设置","Detailed settings"));
                    field(LauncherSettings.this.findField("sensitivity"));
                    field(LauncherSettings.this.findField("aimSensitivity"));
                    field(LauncherSettings.this.findField("zeroSensitivity"));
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
