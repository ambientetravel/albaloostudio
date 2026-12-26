/* دریانامه — sea.js: the sea outside the porthole, drawn live.

   One fragment shader, no library, no footage. It draws a dusk sky, a moving sea and,
   once the camera goes under, the water column down to black. `s.at` is the whole
   interface: height in rough metres above the surface (negative = below).

   const s = Sea(canvas); s.at(1); s.draw(ms)   → null when WebGL is missing, and the
   page keeps its still picture (img/sea-dusk.webp). */
(function () {
  const VS = 'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}';
  const FS = `
precision highp float;
uniform vec2 R; uniform float T, H, D; // H: height over the surface, D: 0 at the surface → 1 at the sea bed
float h1(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float n2(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
  return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}
float fb(vec2 p){float s=0.,a=.5;for(int i=0;i<4;i++){s+=a*n2(p);p=mat2(1.6,1.2,-1.2,1.6)*p+7.3;a*=.5;}return s;}
const vec3 SUN=vec3(.264,.052,.963);
vec3 sky(vec3 d){
  float y=max(d.y,0.);
  vec3 c=mix(vec3(.98,.55,.27),vec3(.70,.40,.34),smoothstep(0.,.07,y));
  c=mix(c,vec3(.30,.28,.37),smoothstep(.04,.24,y));
  c=mix(c,vec3(.075,.12,.21),smoothstep(.17,.62,y));
  float s=max(dot(d,normalize(SUN)),0.);
  c+=vec3(1.,.55,.22)*(pow(s,9.)*.30+pow(s,90.)*.42);
  float cl=fb(vec2(d.x/(y+.10)*1.15+T*.004,2.2/(y+.13)))*smoothstep(.015,.09,y);
  cl=smoothstep(.46,.86,cl);
  c=mix(c,mix(vec3(.96,.56,.36),vec3(.21,.20,.29),smoothstep(.05,.34,y)),cl*.55);
  c+=vec3(1.,.72,.42)*(smoothstep(.99950,.99985,s)*.9+pow(s,900.)*.5);
  return c;
}
float wv(vec2 p,float lod){
  float s=0.,a=1.;vec2 q=p*.16;float t=T*.55;
  for(int i=0;i<5;i++){
    float w=clamp(5.-lod-float(i),0.,1.);w=w*w*(3.-2.*w);
    float n=n2(q+vec2(t*.6,t*.35));n=1.-abs(n*2.-1.);s+=a*w*n*n;
    q=mat2(1.55,1.05,-1.05,1.55)*q+3.1;a*=.46;t*=1.32;}
  return s;}
vec3 above(vec2 uv,float hgt){
  vec3 d=normalize(vec3(uv.x,uv.y+.055,1.55));
  vec3 s=sky(d);
  if(d.y>-.0008){return s;}
  float t=hgt/-d.y;vec2 p=d.xz*t+vec2(0.,T*.9);
  float lod=clamp(log2(1.+t*.055)*1.15,0.,4.6),e=.05+t*.0035;
  float a=wv(p,lod),b=wv(p+vec2(e,0.),lod),c=wv(p+vec2(0.,e),lod);
  float k=.17/(1.+t*.012);
  vec3 n=normalize(vec3((a-b)/e*k*1.6,1.,(a-c)/e*k*1.6));
  float cosv=max(dot(n,-d),0.),f=.02+.98*pow(1.-cosv,5.);
  vec3 r=reflect(d,n);r.y=sqrt(r.y*r.y+.006);
  vec3 deep=mix(vec3(.006,.030,.044),vec3(.012,.060,.072),a*.6);
  vec3 w=mix(deep,sky(r),f);
  float g=pow(max(dot(normalize(r),normalize(SUN)),0.),240.);w+=vec3(1.,.62,.30)*g*1.6;
  float hz=1.-exp(-t*.0026);w=mix(w,sky(vec3(d.x,.004,d.z))*.86,hz*.82);
  return w;}
vec3 below(vec2 uv){
  // light left over at this depth; the eye keeps some blue long after the plants have none
  float l=exp(-D*9.5);
  float up=clamp(uv.y*.62+.55,0.,1.3);
  vec3 c=mix(vec3(.004,.020,.032),vec3(.030,.205,.250),up*up)*l;
  c+=vec3(.30,.42,.36)*pow(up,5.)*exp(-D*30.)*.55;
  vec2 o=uv-vec2(.35,1.75);float an=atan(o.x,-o.y);
  float ray=n2(vec2(an*13.+T*.05,T*.07))*n2(vec2(an*29.-T*.08,3.));
  c+=vec3(.20,.42,.42)*ray*smoothstep(2.7,.2,length(o))*exp(-D*20.)*.85;
  // marine snow: three sheets drifting up as we sink
  for(int i=0;i<3;i++){float z=1.+float(i)*.9;vec2 q=uv*(5.+z*4.)+vec2(sin(T*.10+z)*.4,-D*(46.-z*9.)-T*(.10+.05*z));
    vec2 g=floor(q),f=fract(q)-.5;float r=h1(g+z*17.);vec2 off=(vec2(h1(g+3.1),h1(g+9.7))-.5)*.7;
    float m=smoothstep(.060/z+.012,0.,length(f-off))*step(.70,r);
    c+=vec3(.42,.58,.58)*m*(.10+.42*l)*(.6+.4*sin(T*.8+r*40.));}
  // below the light, the only light is alive
  vec2 q=uv*3.1+vec2(T*.02,-D*22.);vec2 g=floor(q),f=fract(q)-.5;float r=h1(g+71.);
  vec2 off=(vec2(h1(g+5.3),h1(g+1.9))-.5)*.6;float dd=length(f-off);
  float pul=pow(.5+.5*sin(T*.9+r*60.),6.);
  c+=vec3(.16,.72,.82)*exp(-dd*dd*620.)*step(.80,r)*pul*smoothstep(.30,.62,D)*.9;
  return max(c,vec3(.0125,.0285,.044));} // floor = the page's own ink, so the sea bed becomes the contents page
void main(){
  vec2 uv=(2.*gl_FragCoord.xy-R)/min(R.y,R.x*1.35);
  vec3 c;float top=R.y/min(R.y,R.x*1.35);
  // the waterline crosses the lens between H=.55 and H=-.55
  float line=mix(-1.25,1.25,smoothstep(.55,-.55,H))*top;
  line+=.030*sin(uv.x*2.6+T*1.3)+.016*sin(uv.x*6.1-T*1.9)+.05*(n2(vec2(uv.x*1.6,T*.5))-.5);
  float e=uv.y-line,px=2.5/R.y;
  if(e>0.)c=above(uv,max(H,.0)*2.6+.45);else c=below(uv);
  float men=smoothstep(.034,0.,abs(e))*step(-1.2,line/top)*step(line/top,1.2);
  c=mix(c,c*.45+vec3(.10,.20,.21),men*.8);c+=vec3(.75,.55,.38)*smoothstep(px*2.4,0.,abs(e-.006))*men*.55;
  c*=1.-.20*dot(uv*.55,uv*.55);
  c=c/(1.+c*.16);c=pow(max(c,0.),vec3(.90));
  c+=(h1(gl_FragCoord.xy+fract(T)*61.)-.5)/190.;
  gl_FragColor=vec4(c,1.);}`;
  window.Sea = function (canvas, opt = {}) {
    let gl;
    try { gl = canvas.getContext('webgl', { antialias: false, alpha: false, powerPreference: 'low-power', preserveDrawingBuffer: !!opt.keep }); } catch (e) { gl = null; }
    if (!gl) return null;
    const mk = (t, src) => { const s = gl.createShader(t); gl.shaderSource(s, src); gl.compileShader(s); return gl.getShaderParameter(s, gl.COMPILE_STATUS) ? s : (console.warn(gl.getShaderInfoLog(s)), null); };
    const v = mk(gl.VERTEX_SHADER, VS), f = mk(gl.FRAGMENT_SHADER, FS); if (!v || !f) return null;
    const p = gl.createProgram(); gl.attachShader(p, v); gl.attachShader(p, f); gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) return null;
    gl.useProgram(p);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const a = gl.getAttribLocation(p, 'a'); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);
    const U = n => gl.getUniformLocation(p, n), uR = U('R'), uT = U('T'), uH = U('H'), uD = U('D');
    // Resolution follows the machine: start modest, step down if frames run long.
    let q = opt.scale || Math.min(devicePixelRatio || 1, 1.25) * .8, h = 1, d = 0, slow = 0, last = 0, lost = false;
    const size = () => { const r = canvas.getBoundingClientRect(), w = Math.max(2, Math.round(r.width * q)), hh = Math.max(2, Math.round(r.height * q)); if (canvas.width !== w || canvas.height !== hh) { canvas.width = w; canvas.height = hh; } gl.viewport(0, 0, w, hh); };
    canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); lost = true; });
    size();
    return {
      at(height, depth = 0) { h = height; d = depth; }, size,
      get ok() { return !lost; },
      draw(ms) {
        if (lost) return;
        if (last && !opt.scale) { const dt = ms - last; if (dt > 34 && dt < 400) { if (++slow > 14 && q > .34) { q *= .74; slow = 0; size(); } } else if (slow > 0) slow -= .5; }
        last = ms;
        gl.uniform2f(uR, canvas.width, canvas.height); gl.uniform1f(uT, (ms / 1000) % 900); gl.uniform1f(uH, h); gl.uniform1f(uD, d); gl.drawArrays(gl.TRIANGLES, 0, 3);
      },
      rest() { last = 0; },
    };
  };
})();
