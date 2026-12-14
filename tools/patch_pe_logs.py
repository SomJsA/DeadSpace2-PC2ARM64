from pathlib import Path

p = Path(r'F:\DS2-Android-DSH\ext\android-win32-d3d9-host\host\pe.c')
t = p.read_text(encoding='utf-8')

t = t.replace(
    '    if (!image_string(m, dll_va) || !MEM8(dll_va) || !names || !slots) return 0;',
    '    if (!image_string(m, dll_va) || !MEM8(dll_va) || !names || !slots) {\n'
    '        void_log("[host] %s: bad import table dll=%08X names=%08X slots=%08X", m->name, dll_va, names, slots);\n'
    '        return 0;\n'
    '    }')

t = t.replace(
    '        if (i > (UINT32_MAX - names) / 4 || i > (UINT32_MAX - slots) / 4 ||\n'
    '            !image_range(m, names + 4 * i, 4) || !image_range(m, slots + 4 * i, 4)) return 0;',
    '        if (i > (UINT32_MAX - names) / 4 || i > (UINT32_MAX - slots) / 4 ||\n'
    '            !image_range(m, names + 4 * i, 4) || !image_range(m, slots + 4 * i, 4)) {\n'
    '            void_log("[host] %s: import slot %u out of range (names=%08X slots=%08X)", m->name, i, names, slots);\n'
    '            return 0;\n'
    '        }')

t = t.replace(
    '            if (full > UINT32_MAX || !image_string(m, (uint32_t)full) || !MEM8((uint32_t)full)) return 0;',
    '            if (full > UINT32_MAX || !image_string(m, (uint32_t)full) || !MEM8((uint32_t)full)) {\n'
    '                void_log("[host] %s: import name %u out of range (rva=%08X)", m->name, i, entry);\n'
    '                return 0;\n'
    '            }')

t = t.replace(
    '            if (MEM32(d + 12) >= m->size || names_rva >= m->size || MEM32(d + 16) >= m->size ||\n'
    '                !bind_table(m, m->base + MEM32(d + 12), m->base + names_rva,\n'
    '                            m->base + MEM32(d + 16), 1, 0)) return 0;',
    '            if (MEM32(d + 12) >= m->size || names_rva >= m->size || MEM32(d + 16) >= m->size) {\n'
    '                void_log("[host] %s: import descriptor %u out of range (name=%08X first=%08X)",\n'
    '                         m->name, offset / 20, MEM32(d + 12), MEM32(d + 16));\n'
    '                return 0;\n'
    '            }\n'
    '            if (!bind_table(m, m->base + MEM32(d + 12), m->base + names_rva,\n'
    '                            m->base + MEM32(d + 16), 1, 0)) {\n'
    '                void_log("[host] %s: bind failed for %s", m->name,\n'
    '                         (const char *)GPTR(m->base + MEM32(d + 12)));\n'
    '                return 0;\n'
    '            }')

t = t.replace(
    '        if (!terminated) return 0;',
    '        if (!terminated) {\n'
    '            void_log("[host] %s: import directory is unterminated", m->name);\n'
    '            return 0;\n'
    '        }')

t = t.replace(
    '            if (!bind_table(m, field[0], field[3], field[2], (attrs & 1u) != 0, 1)) return 0;',
    '            if (!bind_table(m, field[0], field[3], field[2], (attrs & 1u) != 0, 1)) {\n'
    '                void_log("[host] %s: delay import bind failed at descriptor %u", m->name, offset / 32);\n'
    '                return 0;\n'
    '            }')

p.write_text(t, encoding='utf-8')
print('pe.c instrumented')
