from pathlib import Path

ROOT = Path(r'F:\DS2-Android-DSH')

h = ROOT / 'work' / 'aot' / 'recomp_types.h'
t = h.read_text(encoding='utf-8')
t = t.replace(
    'extern uint32_t g_current_function;',
    'extern uint32_t g_current_function;\nextern void (*g_recomp_enter_hook)(uint32_t address);',
)
h.write_text(t, encoding='utf-8')

c = ROOT / 'work' / 'aot' / 'recomp_core.cpp'
t = c.read_text(encoding='utf-8')
t = t.replace(
    'uint32_t g_current_function = 0;',
    'uint32_t g_current_function = 0;\nvoid (*g_recomp_enter_hook)(uint32_t address) = nullptr;',
)
t = t.replace(
    'extern "C" void ds2_recomp_set_current(uint32_t address) {\n  g_current_function = address;\n}',
    'extern "C" void ds2_recomp_set_current(uint32_t address) {\n'
    '  g_current_function = address;\n'
    '  if (g_recomp_enter_hook != nullptr) g_recomp_enter_hook(address);\n}',
)
c.write_text(t, encoding='utf-8')

p = ROOT / 'work' / 'aot' / 'startup_harness.cpp'
t = p.read_text(encoding='utf-8')
hook = '''  g_recomp_enter_hook = [](uint32_t address) {
    static const uint32_t watch[] = {0x01440790u, 0x0144186Eu, 0x0143CC3Bu,
                                     0x0143CC78u, 0x0143CB4Fu, 0x0143CAD4u,
                                     0x0142FF1Bu, 0x0143CF9Bu};
    for (uint32_t w : watch) {
      if (w == address) {
        std::fprintf(g_log, "enter 0x%08X esp=0x%08X\\n", address, esp);
        std::fflush(g_log);
        break;
      }
    }
  };
  ds2_recomp_set_resolver(resolver);
'''
t = t.replace('  ds2_recomp_set_resolver(resolver);\n', hook, 1)
p.write_text(t, encoding='utf-8')
print('patched enter hook')
