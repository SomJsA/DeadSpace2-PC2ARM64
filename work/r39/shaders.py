"""Convert the user's MarkerPatch SMAA lookup data and translated SM3 sources for GLES 3."""
from extract import *
INPUTS={'SMAAShaders.hpp':'f5548d229be45338da095eb1b60a2a816745b26f18eb8dad7e09b257bcf21c74',
        'SMAATextures.hpp':'dc20a328ff6900aaf199a34834845c5ef288411965a97e5bebdfc80267e4039a'}
def shaders():
    out=['/* Offline translation of MarkerPatch SMAA Ultra. See packaged Notices.txt. */']
    assert json.loads((O/'inputs.json').read_text())==INPUTS
    for f,h in INPUTS.items():assert hashlib.sha256((M/f).read_bytes()).hexdigest()==h
    info=parts('SMAAShaders.hpp')
    for name,blob in info.items():
        assert (O/(name+'.bin')).read_bytes()==blob
        s=(O/(name+'.bin.glsl')).read_text('utf8').replace('precision mediump float;','precision highp float;\nprecision highp sampler2D;')
        assert s.startswith('#version 300 es')
        if name.endswith('VS'):
            # The intermediate targets use the same top-down coordinates as the guest.
            s=s.replace('in vec4 vs_v0;','').replace('in vec4 vs_v1;','')
            s=s.replace('void main()\n{','''void main()
{
    vec2 uv = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
    vec4 vs_v0 = vec4(uv*2.0-1.0,0.0,1.0);
    vec4 vs_v1 = vec4(uv,0.0,1.0);''')
            assert 'gl_VertexID' in s
        elif name=='NeighborhoodBlendingPS':
            # Reproduce D3D9's sRGB texture/sRGB write pair. Unblended pixels stay exact.
            assert s.count('texture2DLod(ps_s0,')==3
            s=s.replace('texture2DLod(ps_s0,','smaaLinear(').replace('void main()', '''vec4 smaaLinear(vec2 uv,float lod){
    vec4 c=textureLod(ps_s0,uv,lod);
    c.rgb=mix(c.rgb/12.92,pow((c.rgb+0.055)/1.055,vec3(2.4)),greaterThan(c.rgb,vec3(0.04045)));
    return c;
}
void main()''')
            s=s[:s.rindex('}')]+'''
    vec3 u=max(ps_oC0.rgb,vec3(0));
    ps_oC0.rgb=mix(12.92*u,1.055*pow(u,vec3(1.0/2.4))-0.055,greaterThan(u,vec3(0.0031308)));
}
'''
        out.append('static const char r36_'+name+'[]=\\n'.replace('\\n','\n')+'\n'.join(json.dumps(l+'\n') for l in s.splitlines())+';')
    for name,blob in parts('SMAATextures.hpp').items():
        assert len(blob)=={'AreaTex':25600,'SearchTex':1024}[name]
        out.append('static const unsigned char r36_'+name+'[]={\n'+
            '\n'.join(','.join(str(v) for v in blob[i:i+32])+',' for i in range(0,len(blob),32))+'};')
    return ('\n'.join(out)+'\n').encode()
