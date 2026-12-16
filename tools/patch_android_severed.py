"""Register the optional episode at the end of the statically lifted front-end constructor."""
from pathlib import Path
import sys

root = Path(sys.argv[1]) / "deadspace2"
unit = root / "functions_0414.c"
text = unit.read_text(encoding="utf8")
anchor = "    edi = POP32_VAL(esp); /* 0x00AA0CA7: pop edi */"
insertion = """    /* DS2 Android: original AddEpisode copies all five strings. */
    {
        extern int ds2_episode_args(uint32_t *args);
        extern void ds2_episode_done(uint32_t *args, uint32_t count);
        uint32_t episode[5];
        if (MEM32(esi + 0x984) == 1 && ds2_episode_args(episode)) {
            PUSH32(esp, 0u);
            PUSH32(esp, 0u);
            PUSH32(esp, 0u);
            PUSH32(esp, episode[4]);
            PUSH32(esp, episode[3]);
            PUSH32(esp, episode[2]);
            PUSH32(esp, episode[1]);
            PUSH32(esp, episode[0]);
            ecx = esi;
            RECOMP_CALL(sub_00A93520);
            RECOMP_FLAGS_IN();
            ds2_episode_done(episode, MEM32(esi + 0x984));
        }
    }
"""
if (text.count(anchor) != 1 or "void sub_00AA09E0(void)" not in text
        or "void sub_00A93520(void);" not in (root / "functions.h").read_text(encoding="utf8")):
    raise ValueError("review DS2 front-end and episode registration ABI")
if insertion + anchor not in text:
    if "ds2_episode_args" in text:
        raise ValueError("unexpected previous DS2 episode registration")
    unit.write_bytes(text.replace(anchor, insertion + anchor).encode("utf8"))
# Only FE66 and the opening logo. Keep the original movie player's cleanup path.
for number, address, first, code in [
    ("0281", "0071C500", "    PUSH32(esp, esi); /* 0x0071C500: push esi */", """    {
        extern int ds2_skip_intro;
        if (ds2_skip_intro && SMEM32(esp + 4) == 0x46453636u) {
            eax = 0;
            RECOMP_FLAGS_OUT(); esp += 8; RECOMP_REGS_OUT(); return;
        }
    }
"""),
    ("0618", "013C5960", "    _flag_a = (uint32_t)(esp); _flag_b = (uint32_t)(0x10u);", """    {
        extern uint32_t ds2_intro_movie(uint32_t movie);
        SMEM32(esp + 4) = ds2_intro_movie(SMEM32(esp + 4));
    }
"""),
]:
    target = root / f"functions_{number}.c"
    text = target.read_text(encoding="utf8")
    anchor = "L_" + address + ":" + chr(10)
    if text.count(anchor + code + first) == 1:
        continue
    if text.count(anchor + first) != 1:
        raise ValueError("review DS2 intro ABI " + address)
    target.write_bytes(text.replace(anchor + first, anchor + code + first).encode("utf8"))
# Keep fast direction changes in the current time slot. The original compare/add
# still advances time and records every button edge, even on consecutive frames.
controller = root / "functions_0303.c"
text = controller.read_text(encoding="utf8")
anchor = "    /* cmp edi, MEM32(eax + esi + 0x58) */ /* 0x0077E280: cmp edi, dword ptr [eax + esi + 0x58] */"
history = """    {
        extern int ds2_fix_input_history;
        if (ds2_fix_input_history && ecx < 16u &&
            MEM32(eax + esi + 0x5C) == ebx && MEM32(eax + esi + 0x60) < 33u)
            MEM32(eax + esi + 0x58) = edi;
    }
"""
if history + anchor not in text:
    if (text.count(anchor) != 1 or "ds2_fix_input_history" in text
            or "0x0077E292: add dword ptr [ecx + esi], edx" not in text):
        raise ValueError("review DS2 controller history layout")
    controller.write_bytes(text.replace(anchor, history + anchor).encode("utf8"))
print("DS2 episode, intro and input history settings verified")
