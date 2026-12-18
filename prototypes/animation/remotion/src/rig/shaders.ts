// One full-screen pass composites the rig: plate -> body layer -> head layer (each with its own backward
// warp), part sprites sampled in the head's warped space, then scene light (candle flicker, lantern glow)
// and rain on the window. A second pass draws dust motes as soft points. No transform is ever applied to
// the frame as a whole: every motion is a local warp weighted by a painted mask.
export const VS = `#version 300 es
in vec2 p; void main(){ gl_Position = vec4(p, 0., 1.); }`;

const SLOT = (i: number) => `
  if (uSW[${i}] > 0.001) { vec2 su = (q - uSR[${i}].xy) / uSR[${i}].zw;
    if (su.x >= 0. && su.y >= 0. && su.x <= 1. && su.y <= 1.) { vec4 s = texture(uS${i}, su); c = mix(c, s.rgb, s.a * uSW[${i}]); } }`;

export const NSLOTS = 7; // 0,1 mouth; 2..6 eyes (knowing, ominous, half, closed, spare)

export const FS = `#version 300 es
precision highp float;
out vec4 o;
uniform vec2 uSize; uniform float uT;
uniform sampler2D uPlate, uBody, uHead, uW1, uW2, uW3, uW4;
${Array.from({ length: NSLOTS }, (_, i) => `uniform sampler2D uS${i};`).join(" ")}
uniform vec4 uSR[${NSLOTS}]; uniform float uSW[${NSLOTS}];
uniform vec2 uNeck, uHeadT, uHair, uCoat, uLantern, uGaze;
uniform float uRoll, uYawPx, uPitchPx, uJaw, uBrow, uBreath, uFlicker, uGlow, uRain, uMouthSplit;
uniform vec3 uSclera;

vec4 tx(sampler2D s, vec2 q){ return texture(s, q / uSize); }
float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }

vec2 headSrc(vec2 p){
  vec2 q = p - uHeadT;
  float cr = cos(uRoll), sr = sin(uRoll);
  vec2 d = q - uNeck; q = uNeck + vec2(cr * d.x + sr * d.y, -sr * d.x + cr * d.y);
  vec2 r = q;
  for (int i = 0; i < 3; i++) {
    vec4 w1 = tx(uW1, r); float br = tx(uW2, r).a;
    float z = w1.g * 2. - 1.;
    r = q - vec2(z * uYawPx, z * uPitchPx) - w1.r * uHair - vec2(0., w1.a * uJaw) + vec2(0., br * uBrow);
  }
  return r;
}
vec2 bodySrc(vec2 p){
  vec2 r = p;
  for (int i = 0; i < 2; i++) {
    vec4 w1 = tx(uW1, r); vec4 w3 = tx(uW3, r);
    r = p + vec2(0., w1.b * uBreath) - w3.r * uCoat - w3.b * uLantern - w3.a * uHeadT * 0.6;
  }
  return r;
}

float rain(vec2 p, float t){
  float s = 0.;
  for (int l = 0; l < 2; l++) {
    float sc = l == 0 ? 1. : 0.6;
    vec2 g = vec2(p.x / (9. * sc), p.y / (140. * sc) - t * (5.5 + float(l) * 2.));
    float col = floor(g.x); g.y += hash(vec2(col, float(l))) * 17.;
    float cell = floor(g.y); float f = fract(g.y);
    float on = step(0.82, hash(vec2(col, cell + float(l) * 31.)));
    float xw = 1. - abs(fract(g.x) - 0.5) * 2.;
    s += on * smoothstep(0., 0.08, f) * smoothstep(0.55, 0.12, f) * pow(xw, 6.) * (l == 0 ? 1. : 0.5);
  }
  return s;
}

void main(){
  vec2 p = vec2(gl_FragCoord.x, uSize.y - gl_FragCoord.y);
  // 1. room plate (static camera); rain streaks only inside the window mask
  vec3 c = tx(uPlate, p).rgb;
  float win = tx(uW2, p).r;
  if (win > 0.01) c += win * uRain * rain(p, uT) * vec3(0.55, 0.62, 0.7);
  // 2. body layer: breathing, coat spring, lantern gesture, collar follows the head a little
  vec4 b = tx(uBody, bodySrc(p)); c = mix(c, b.rgb, b.a);
  // 3. head layer with face parts
  vec2 q = headSrc(p);
  vec4 h = tx(uHead, q);
  vec3 hc = h.rgb;
  { vec3 cc = hc;
    // gaze: move the iris inside the eye opening; uncovered sclera gets the measured sclera colour
    float eo = tx(uW3, q).g;
    if (eo > 0.01 && dot(uGaze, uGaze) > 0.01) {
      vec2 qi = q - uGaze; float ir = tx(uW4, qi).r * tx(uW3, qi).g; float ir0 = tx(uW4, q).r;
      vec3 under = mix(cc, uSclera, ir0);
      cc = mix(cc, mix(under, tx(uHead, qi).rgb, ir), eo);
    }
    vec3 c2 = cc;
    { vec3 c = c2; ${Array.from({ length: NSLOTS }, (_, i) => SLOT(i)).join("\n")} c2 = c; }
    hc = c2; }
  c = mix(c, hc, h.a);
  // 4. scene light: candle flicker on everything the candles light (room and Lotus), lantern glow pulse
  vec4 w2 = tx(uW2, p);
  c *= 1. + uFlicker * w2.g * vec3(0.16, 0.11, 0.05);
  c += uGlow * w2.b * vec3(0.10, 0.22, 0.13);
  o = vec4(clamp(c, 0., 1.), 1.);
}`;

export const DUST_VS = `#version 300 es
in vec4 a; // x, y, size, brightness
uniform vec2 uSize; uniform sampler2D uW2;
out float vB;
void main(){
  vec2 p = a.xy; gl_Position = vec4(p.x / uSize.x * 2. - 1., 1. - p.y / uSize.y * 2., 0., 1.);
  gl_PointSize = a.z;
  vec4 w = texture(uW2, p / uSize);
  vB = a.w * (0.25 + 1.6 * w.g + 1.2 * w.b);
}`;
export const DUST_FS = `#version 300 es
precision highp float; in float vB; out vec4 o;
void main(){ vec2 d = gl_PointCoord - 0.5; float r = length(d) * 2.; float a = smoothstep(1., 0., r); a *= a;
  o = vec4(vec3(1., 0.86, 0.62) * vB * a, 0.); }`;
