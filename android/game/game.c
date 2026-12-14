/* Dead Space 2 port: the definitions port_game.h declares. */
#include <stddef.h>
#include <stdint.h>
#include "port_game.h"

const char *const port_game_pseudo_dlls[] = { "" };
const size_t port_game_pseudo_dll_count = 0;

/* D3DX9 43 (the game's) is answered by the host's D3DX9 25 exports: the two imported
 * entry points (D3DXGetShaderConstantTable, D3DXLoadSurfaceFromSurface) exist there. */
const port_dll_alias port_game_dll_aliases[] = { {"d3dx9_43.dll", "d3dx9_25.dll"} };
const size_t port_game_dll_alias_count = 1;

const port_reg_value port_game_registry[] = { {"", "", 0, 0, ""} };
const size_t port_game_registry_count = 0;
const char *const port_game_registry_keys[] = { "" };
const size_t port_game_registry_key_count = 0;

const port_text port_game_texts[] = { {"", "", ""} };
const size_t port_game_text_count = 0;

void port_game_frame(void) {}

int port_game_state(void) { return PORT_STATE_GAMEPLAY; }

int port_game_hidden_file(const char *leaf) { (void)leaf; return 0; }

const uint64_t d3d_shipped_pairs[][3] = { {0, 0, 0} };
const uint32_t d3d_shipped_pair_count = 0;
