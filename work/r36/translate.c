#include <stdio.h>
#include "mojoshader.h"
int main(void){
    unsigned char blob[32768];
    size_t n=fread(blob,1,sizeof blob,stdin);
    const MOJOSHADER_parseData *pd=MOJOSHADER_parse(MOJOSHADER_PROFILE_GLSLES3,"main",blob,n,NULL,0,NULL,0,NULL,NULL,NULL);
    for(int i=0;i<pd->error_count;i++)fprintf(stderr,"%d %s\n",pd->errors[i].error_position,pd->errors[i].error);
    if(!pd->output||pd->error_count)return 1;
    fwrite(pd->output,1,pd->output_len,stdout);MOJOSHADER_freeParseData(pd);return 0;
}