#pragma once
#include <stdint.h>
typedef struct { int severed,icons,overlay,marker,anisotropy,skip,history,invert; } DS2Packs;
/* Returns NULL on success, otherwise the offending relative path (static). */
const char *ds2_check_data(const char *,const char *,DS2Packs *);
