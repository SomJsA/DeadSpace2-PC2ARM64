    /* 37/38 are dimensions only for shop grids. Reuse them for bench
       availability and inventory count. Read only the sampled node, on
       the owner thread. No game calls or writes. This must run even in
       the short directional transition used to acknowledge a focus pick. */
    unsigned player=MEM32(a+0x50);
    int purse=som_range(player,0x430)&&MEM32(player)==0x1b294d0;
    if(purse)v[6]=MEM32(player+0x42c);  /* Player +0x248 getter */
    if(som_range(cursor,0x35)){
        /* 88e6f0 checks spent, linked, and available power nodes.
           875550 follows prerequisite IDs at 0x0c, NOT navigation links. */
        int linked=MEM8(cursor+0x34)!=0,known=1;
        for(unsigned d=0;d<4&&!linked;d++){
            unsigned link=MEM32(cursor+0xc+4*d);
            if(!link)continue;
            for(unsigned j=0;j<n;j++)if(id[j]==link){
                if(som_range(node[j],0x30))linked=MEM32(node[j]+0x2c)!=0;
                else known=0;
                break;
            }
        }
        if(MEM32(cursor+0x2c))v[5]=1;
        else if(!linked&&known)v[5]=2;
        else if(purse&&linked)v[5]=v[6]?4:3;
    }
