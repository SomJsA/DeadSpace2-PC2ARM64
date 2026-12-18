        /* Local diagnostic only. Small menu ordinals, no names, pointers or item data. */
        if(som_range(a,0x1f0)){
            static __thread unsigned priorProbe[16];
            unsigned stats[16]={obs.lastState[4],MEM32(a+0x60)};
            for(int j=2;j<16;j++){
                unsigned value=MEM32(a+0x1b8+(j-2)*4);
                stats[j]=value<64?value:99;
            }
            if(memcmp(stats,priorProbe,sizeof stats)){
                memcpy(priorProbe,stats,sizeof stats);
                void_log("[probe47] state=%u area=%u row=%u col=%u c0=%u %u %u %u d0=%u %u %u %u e0=%u %u %u %u",stats[0],stats[1],stats[2],stats[3],stats[4],stats[5],stats[6],stats[7],stats[8],stats[9],stats[10],stats[11],stats[12],stats[13],stats[14],stats[15]);
            }
        }
