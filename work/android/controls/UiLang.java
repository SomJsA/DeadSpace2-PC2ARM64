package io.github.ds2port;

import android.content.Context;
import java.util.Locale;

/** System-locale launcher copy. Chinese remains Chinese, other locales use English. */
final class UiLang {
    private UiLang() {}
    private static final String PREF_LANGUAGE = "launcher.language.override";
    private static volatile int override = -1;

    static void configure(Context context) {
        int saved = context.getSharedPreferences("ds2port", Context.MODE_PRIVATE)
                .getInt(PREF_LANGUAGE, -1);
        override = saved == 0 || saved == 1 ? saved : -1;
    }
    static void toggle(Context context) {
        int next = english() ? 0 : 1;
        context.getSharedPreferences("ds2port", Context.MODE_PRIVATE)
                .edit().putInt(PREF_LANGUAGE, next).apply();
        override = next;
    }
    static String languageButton() { return english() ? "中文" : "English"; }
    static boolean english() {
        if (override == 0) return false;
        if (override == 1) return true;
        String language = Locale.getDefault().getLanguage();
        return language == null || !language.toLowerCase(Locale.ROOT).startsWith("zh");
    }
    static String t(String zh, String en) { return english() ? en : zh; }
    static String section(String zh) {
        if (!english()) return zh;
        if ("操控".equals(zh)) return "Controls";
        if ("显示".equals(zh)) return "Display";
        if ("图像细节".equals(zh)) return "Image quality";
        if ("声音与字幕".equals(zh)) return "Audio and subtitles";
        if ("其他选项".equals(zh)) return "Other options";
        if ("调试".equals(zh)) return "Debug";
        return zh;
    }
    static String title(String id, String zh) {
        if (!english()) return zh;
        switch(id) {
            case "mode": return "Control scheme"; case "resolution": return "Resolution";
            case "fps": return "Frame rate"; case "autoRefresh": return "Match refresh rate";
            case "vsync": return "Vertical sync"; case "fxaa": return "Anti-aliasing";
            case "af": return "Anisotropic filtering"; case "Shadows": return "Shadows";
            case "ShaderQuality": return "Shader quality"; case "HighLightQuality": return "Highlight quality";
            case "Decals": return "Decals"; case "Bloom": return "Bloom"; case "Glow": return "Glow";
            case "DoF": return "Depth of field"; case "Blur": return "Blur";
            case "ActorMotionBlur": return "Actor motion blur"; case "Distortion": return "Distortion";
            case "Flare": return "Lens flare"; case "ManipColor": return "Color grading";
            case "subtitles": return "Subtitles"; case "MusicVol": return "Music volume";
            case "SFXVol": return "Sound effects volume"; case "VoiceVol": return "Voice volume";
            case "sensitivity": return "Look sensitivity"; case "aimSensitivity": return "Aim sensitivity";
            case "opacity": return "Touch opacity";
            case "invertX": return "Invert horizontal look"; case "invertY": return "Invert vertical look";
            case "assist": return "Aim assist"; case "history": return "Stick input history fix";
            case "abxy": return "ABXY layout"; case "skip": return "Skip intro marker";
            case "supersample": return "Supersampling"; case "sharpen": return "Sharpening";
            case "fontScale": return "Subtitle size"; case "stateOverlay": return "State diagnostic overlay"; default: return zh;
        }
    }
    static String note(String id, String zh) {
        if (!english()) return zh;
        switch(id) {
            case "mode": return "SomJs is the two-finger scheme. DV is the three-finger scheme. Pure gamepad hides touch controls.";
            case "resolution": return "Smart resolution fits the current app surface and keeps the aspect ratio.";
            case "fps": return "90 and 120 FPS are experimental. Display mode, heat and system scheduling can reduce the actual rate.";
            case "autoRefresh": return "Requests a matching display mode for the selected frame-rate cap.";
            case "vsync": return "Keeps presentation synchronized with EGL. Turn it off only for experiments.";
            case "fxaa": return "FXAA, SMAA 1x or off. Higher supersampling can improve edges but costs memory and GPU time.";
            case "supersample": return "Renders above the output resolution, then resolves down. 2x is the sharpest and most expensive option.";
            case "sharpen": return "Adds a post-process edge pass. Too much can make ringing and aliasing more visible.";
            case "aimSensitivity": return "Aim uses a steeper curve. 200% is about 3x the previous aimed speed at normal=100. Values above 300% use a softened experimental curve.";
            case "fontScale": return "Marker Patch subtitle scale. Larger Chinese subtitles can split into additional segments or exceed the safe area.";
            case "history": return "Enables the joystick input-history compatibility fix.";
            case "abxy": return "Swaps the ABXY labels and touch hit positions together.";
            case "skip": return "Skips the intro marker movie during startup.";
            case "stateOverlay": return "Shows scene, S5, input and save-state readouts for diagnosis. It does not change game logic.";
            default: return zh;
        }
    }
    static String label(String id, int index, String zh) {
        if (!english()) return zh;
        if ("mode".equals(id)) return new String[]{"SomJs Compact","DV Compact","XInput gamepad (no overlay)","Dual stick"}[index];
        if ("sensitivity".equals(id)) {
            String[] values={"50%","75%","100%","125%","150%","175%","200%","250%","300% (experimental)","400% (experimental)","500% (experimental)","750% (experimental)","1000% (experimental)","1250% (experimental)","1500% (experimental)"};
            return values[Math.min(index,values.length-1)];
        }
        if ("aimSensitivity".equals(id)) {
            String[] values={"40%","50%","65%","75%","85%","100%","115%","125%","150%","175%","200%","250%","300% (experimental)","350% (experimental)","400% (experimental)","500% (experimental)","750% (experimental)","1000% (experimental)","1250% (experimental)","1500% (experimental)","1750% (experimental)","2000% (experimental)","2250% (experimental)","2500% (experimental)"};
            return values[Math.min(index,values.length-1)];
        }
        if ("resolution".equals(id)) return new String[]{"Native 1:1","Smart 540p","Smart 720p","Smart 900p","Smart 1080p"}[index];
        if ("fps".equals(id)) return new String[]{"30 FPS","45 FPS","60 FPS","90 FPS (experimental)","120 FPS (experimental)"}[index];
        if ("autoRefresh".equals(id)||"vsync".equals(id)||"Shadows".equals(id)||"ShaderQuality".equals(id)||"HighLightQuality".equals(id)||"Decals".equals(id)||"Bloom".equals(id)||"Glow".equals(id)||"DoF".equals(id)||"Blur".equals(id)||"ActorMotionBlur".equals(id)||"Distortion".equals(id)||"Flare".equals(id)||"ManipColor".equals(id)||"subtitles".equals(id)||"invertX".equals(id)||"invertY".equals(id)||"assist".equals(id)||"history".equals(id)||"abxy".equals(id)||"skip".equals(id)||"stateOverlay".equals(id)) return index==0?"Off":"On";
        if ("fxaa".equals(id)) return new String[]{"Off","FXAA","SMAA 1x"}[index];
        if ("af".equals(id)) return new String[]{"Game default","2x","4x","8x","16x"}[index];
        if ("supersample".equals(id)) return new String[]{"Off","1.25x","1.5x","2x"}[index];
        if ("sharpen".equals(id)) return new String[]{"Off","Low","Medium","High"}[index];
        if ("fontScale".equals(id)) return new String[]{"Original cap","Match resolution · 1x","Match resolution · 1.1x","Match resolution · 1.25x","Match resolution · 1.5x","Match resolution · 1.75x"}[index];
        if ("aimSensitivity".equals(id)&&index==10) return "200% · about 3x previous aim";
        return zh.replace("（实验）"," (experimental)").replace("×","x").replace("游戏默认","Game default");
    }
    static String[] labels(String id, String[] zh) { String[] out=new String[zh.length]; for(int i=0;i<zh.length;i++)out[i]=label(id,i,zh[i]); return out; }
}
