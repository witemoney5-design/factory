// Prototype B (seated, interacting with a book): two passes.
// Pass 1 is the Prototype A rig shader (plate -> chair -> body -> head with face sprites, scene light, rain)
// rendered into a texture; the chair is its own layer between the room plate and Lotus.
// Pass 2 composites the layers in front of her, in depth order: table (with the lantern and the book block)
// -> pages -> cover shadow -> cover (3D hinge, projected) -> arm shadow -> forearm and hand (rigid part on an
// elbow pivot) -> front layer. Every moving layer is drawn through its own inverse transform (screen -> texture),
// computed per frame by prototypes/animation/protoB/scene.py. The subtle camera push-in is the only transform
// shared by all layers.
import { FS } from "./shaders";

export const FS_B1 = FS.replace("uniform sampler2D uPlate,", "uniform sampler2D uChair; uniform sampler2D uPlate,").replace(
  "  // 2. body layer",
  "  { vec4 ch = tx(uChair, p); c = mix(c, ch.rgb, ch.a); }\n  // 2. body layer",
);

export const FS_B2 = `#version 300 es
precision highp float;
out vec4 o;
uniform vec2 uSize; uniform float uZoom; uniform vec2 uZoomC;
uniform sampler2D uPass1, uTable, uPages, uCover, uInside, uArm, uArmSh, uSoft, uFront, uW2;
uniform mat3 uHp, uHc, uHs, uA, uAs;
uniform float uPagesOn, uCoverOn, uCoverFace, uShK, uArmShK, uFlicker, uGlow, uFrontOn;

vec4 tx(sampler2D s, vec2 q){ return texture(s, q / uSize); }
vec2 proj(mat3 h, vec2 p){ vec3 r = h * vec3(p, 1.); return r.xy / r.z; }
bool inside(vec2 uv){ return uv.x >= -0.01 && uv.y >= -0.01 && uv.x <= 1.01 && uv.y <= 1.01; }
vec3 lit(vec3 c, vec4 w2){ return c * (1. + uFlicker * w2.g * vec3(0.16, 0.11, 0.05)) + uGlow * w2.b * vec3(0.10, 0.22, 0.13); }

void main(){
  vec2 s = vec2(gl_FragCoord.x, uSize.y - gl_FragCoord.y);
  vec2 p = uZoomC + (s - uZoomC) / uZoom;               // camera push-in
  vec3 c = texture(uPass1, vec2(p.x / uSize.x, 1. - p.y / uSize.y)).rgb;
  vec4 w2 = tx(uW2, p);
  vec4 t = tx(uTable, p); c = mix(c, lit(t.rgb, w2), t.a);
  if (uPagesOn > 0.5) { vec2 uv = proj(uHp, p); if (inside(uv)) { vec4 pg = texture(uPages, uv);
    c = mix(c, lit(pg.rgb, w2), pg.a); } }
  if (uShK > 0.001) { vec2 uv = proj(uHs, p); if (inside(uv)) c *= 1. - uShK * texture(uSoft, uv).a; }
  if (uCoverOn > 0.5) { vec2 uv = proj(uHc, p); if (inside(uv)) {
    vec4 cv = uCoverFace > 0. ? texture(uCover, uv) : texture(uInside, uv); c = mix(c, lit(cv.rgb, w2), cv.a); } }
  if (uArmShK > 0.001) { vec2 q = proj(uAs, p); c *= 1. - uArmShK * tx(uArmSh, q).a; }
  { vec2 q = proj(uA, p); vec4 a = tx(uArm, q); c = mix(c, lit(a.rgb, w2), a.a); }
  if (uFrontOn > 0.5) { vec4 f = tx(uFront, p); c = mix(c, lit(f.rgb, w2), f.a); }
  o = vec4(clamp(c, 0., 1.), 1.);
}`;
