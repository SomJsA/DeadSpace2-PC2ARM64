    /* The same bounded, one-based index used by PlayerMX9InventorySM.
       0 unknown, 1 empty, 2 other item, 3 supply or trade item, 4 equipped, 5 ammunition. */
    if(r[4]==1&&r[31]&&r[30]){
        int slot=(int)r[30];
        unsigned bag=slot<0?0xc04:0xbd0;
        unsigned items=MEM32(p+bag+4),n=MEM32(p+bag+8);
        unsigned i=slot<0?(unsigned)(-slot-1):(unsigned)(slot-1);
        if(n<=96&&i<30){
            if(i>=n)r[23]=1;
            else if(som_range(items,n*12)){
                unsigned ref=MEM32(items+12*i+4);
                if(!ref||ref==16)r[23]=1;
                else if(ref>16&&som_range(ref-16,4)){
                    unsigned kind=MEM32(ref-16);
                    r[23]=slot<0?4:kind==0x1b4f1b8?3:kind==0x1b4f908?5:2;
                }
            }
        }
    }
    static __thread unsigned lastBag[3];
    unsigned fields[3]={r[22],r[23],r[30]};
    if(memcmp(lastBag,fields,sizeof fields)){
        memcpy(lastBag,fields,sizeof fields);
        void_log("[rig47] state=%u item=%u focus=%d",r[22],r[23],(int)r[30]);
    }
