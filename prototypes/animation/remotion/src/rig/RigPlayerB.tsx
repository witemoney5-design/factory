import React, { useEffect, useMemo, useRef, useState } from "react";
import { continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { DUST_FS, DUST_VS, NSLOTS, VS } from "./shaders";
import { FS_B1, FS_B2 } from "./shadersB";
import { evaluate, noise1 } from "./perf";
import type { Rig, Track } from "./types";

// Prototype B player: the Prototype A rig (face, head, body, breathing, light, rain) in pass 1, then the seated
// scene's own layers in pass 2 (table, book, cover on a hinge, forearm + hand on an elbow pivot, shadows).
// Per-frame object motion comes from scene.json (prototypes/animation/protoB/scene.py), not from this file.
export type SceneFrame = {
  arm: number[]; armsh: number[]; armsh_k: number; elbow: [number, number];
  pages: number[] | null; cover: number[] | null; cover_face: number; csh: number[] | null; csh_k: number;
  zoom: number; look: number; glow_boost: number;
};
export type Scene = { layers: Record<string, string>; zoom_center: [number, number]; frames: SceneFrame[] };

type GLState = { gl: WebGL2RenderingContext; p1: WebGLProgram; p2: WebGLProgram; dust: WebGLProgram; tex: Record<string, WebGLTexture>; quad: WebGLBuffer; dbuf: WebGLBuffer; fbo: WebGLFramebuffer; fbTex: WebGLTexture };

async function bitmap(url: string) {
  const r = await fetch(url); if (!r.ok) throw new Error(`fetch ${url}: ${r.status}`);
  return createImageBitmap(await r.blob(), { premultiplyAlpha: "none", colorSpaceConversion: "none" });
}
function compile(gl: WebGL2RenderingContext, vs: string, fs: string) {
  const mk = (type: number, src: string) => {
    const s = gl.createShader(type)!; gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) || "shader");
    return s;
  };
  const p = gl.createProgram()!; gl.attachShader(p, mk(gl.VERTEX_SHADER, vs)); gl.attachShader(p, mk(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p) || "link");
  return p;
}
function dust(t: number, W: number, H: number, n = 60) {
  const a = new Float32Array(n * 4);
  for (let i = 0; i < n; i++) {
    const r = (k: number) => { const s = Math.sin(i * 91.7 + k * 13.3) * 43758.5453; return s - Math.floor(s); };
    const depth = r(1); const sp = 6 + 14 * depth;
    let x = r(2) * W + noise1(t * 0.15 + i) * 60 + t * sp * (r(3) - 0.5);
    let y = r(4) * H - t * sp * (0.3 + r(5) * 0.5) + noise1(t * 0.2 + i * 3.3) * 40;
    x = ((x % W) + W) % W; y = ((y % H) + H) % H;
    a.set([x, y, 2 + depth * depth * 9, (0.05 + 0.1 * r(6)) * (1 - depth * 0.5) * (0.7 + 0.3 * noise1(t * 1.3 + i))], i * 4);
  }
  return a;
}
const I3 = [1, 0, 0, 0, 1, 0, 0, 0, 1];

export const RigPlayerB: React.FC<{ rigDir: string; track: Track; scene: Scene }> = ({ rigDir, track, scene }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const canvas = useRef<HTMLCanvasElement>(null);
  const [rig, setRig] = useState<Rig | null>(null);
  const [gs, setGs] = useState<GLState | null>(null);
  const [loadHandle] = useState(() => delayRender("rig assets"));
  const url = (f: string) => staticFile(`${rigDir}/${f}`);

  useEffect(() => {
    (async () => {
      const r: Rig = await (await fetch(url("rig.json"))).json();
      const gl = canvas.current!.getContext("webgl2", { preserveDrawingBuffer: true, antialias: false, alpha: false, premultipliedAlpha: false })!;
      const p1 = compile(gl, VS, FS_B1), p2 = compile(gl, VS, FS_B2), dprog = compile(gl, DUST_VS, DUST_FS);
      const files: Record<string, string> = { ...r.layers, ...r.maps, ...scene.layers };
      for (const [k, s] of Object.entries(r.sprites)) files["s:" + k] = s.file;
      const tex: Record<string, WebGLTexture> = {};
      await Promise.all(Object.entries(files).map(async ([k, f]) => {
        const bm = await bitmap(url(f));
        const t = gl.createTexture()!; gl.bindTexture(gl.TEXTURE_2D, t);
        gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, bm);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        tex[k] = t;
      }));
      const [W, H] = r.size;
      const fbTex = gl.createTexture()!; gl.bindTexture(gl.TEXTURE_2D, fbTex);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, W, H, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      const fbo = gl.createFramebuffer()!; gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, fbTex, 0);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      const quad = gl.createBuffer()!; gl.bindBuffer(gl.ARRAY_BUFFER, quad); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
      setRig(r); setGs({ gl, p1, p2, dust: dprog, tex, quad, dbuf: gl.createBuffer()!, fbo, fbTex });
      continueRender(loadHandle);
    })().catch((e) => { console.error(e); throw e; });
  }, []);

  const states = useMemo(() => (rig ? evaluate(track, rig, fps) : null), [rig, track, fps]);

  useEffect(() => {
    if (!rig || !gs || !states) return;
    const h = delayRender("draw " + frame);
    const { gl, tex } = gs; const P = rig.params;
    const st = states[Math.min(frame, states.length - 1)];
    const sf = scene.frames[Math.min(frame, scene.frames.length - 1)];
    const [W, H] = rig.size;
    const quadAttr = (prog: WebGLProgram) => { gl.bindBuffer(gl.ARRAY_BUFFER, gs.quad); const lp = gl.getAttribLocation(prog, "p"); gl.enableVertexAttribArray(lp); gl.vertexAttribPointer(lp, 2, gl.FLOAT, false, 0, 0); };
    // ---- pass 1: rig into the framebuffer
    gl.bindFramebuffer(gl.FRAMEBUFFER, gs.fbo); gl.viewport(0, 0, W, H); gl.useProgram(gs.p1); gl.disable(gl.BLEND); quadAttr(gs.p1);
    let U = (n: string) => gl.getUniformLocation(gs.p1, n);
    let unit = 0;
    const bind = (name: string, t: WebGLTexture) => { gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(U(name), unit); unit++; };
    bind("uPlate", tex.plate); bind("uChair", tex.chair); bind("uBody", tex.body); bind("uHead", tex.head);
    bind("uW1", tex.w1); bind("uW2", tex.w2); bind("uW3", tex.w3); bind("uW4", tex.w4);
    // eyes: looking down at the book lowers the upper lid (half-closed sprite), blinks still win
    const eyes = st.eyes.map((e) => ({ ...e }));
    const half = eyes.find((e) => e.id === rig.eyes.half);
    // a step (2-frame cross-fade) rather than a partial blend: the sprite's iris over the gaze-shifted base iris
    // doubled the iris at partial weights (seen at t=0.5 s in the v1 stills)
    if (half) half.w = Math.max(half.w, Math.min(1, Math.max(0, (sf.look - 0.4) / 0.2)));
    const slots = [...st.mouth, ...eyes];
    const rects = new Float32Array(NSLOTS * 4), ws = new Float32Array(NSLOTS);
    for (let i = 0; i < NSLOTS; i++) {
      const s = slots[i]; const sp = s && s.id ? rig.sprites[s.id] : null;
      if (sp) { bind(`uS${i}`, tex["s:" + s.id]); rects.set(sp.rect, i * 4); ws[i] = s.w; } else { bind(`uS${i}`, tex.w4); ws[i] = 0; }
    }
    gl.uniform4fv(U("uSR"), rects); gl.uniform1fv(U("uSW"), ws);
    gl.uniform2f(U("uSize"), W, H); gl.uniform1f(U("uT"), st.t);
    gl.uniform2f(U("uNeck"), rig.pivots.neck[0], rig.pivots.neck[1]);
    gl.uniform2f(U("uHeadT"), st.headT[0], st.headT[1]);
    gl.uniform2f(U("uHair"), st.hair[0], st.hair[1]);
    gl.uniform2f(U("uCoat"), st.coat[0], st.coat[1]);
    gl.uniform2f(U("uLantern"), sf.elbow[0], sf.elbow[1]); // w3.b = upper-arm weight: follows the elbow
    gl.uniform2f(U("uGaze"), st.gaze[0] * P.gaze_px, -st.gaze[1] * P.gaze_px * 0.6);
    gl.uniform1f(U("uRoll"), (st.roll * Math.PI) / 180);
    gl.uniform1f(U("uYawPx"), Math.sin((st.yaw * Math.PI) / 180) * P.depth_px);
    gl.uniform1f(U("uPitchPx"), Math.sin((st.pitch * Math.PI) / 180) * P.depth_px);
    gl.uniform1f(U("uJaw"), st.jaw * P.jaw_px);
    gl.uniform1f(U("uBrow"), st.brow * P.brow_px);
    gl.uniform1f(U("uBreath"), st.breath * P.breath_px);
    const flicker = st.flicker * (P.flicker ?? 1), glow = st.glow * (P.glow ?? 1) + sf.glow_boost;
    gl.uniform1f(U("uFlicker"), flicker); gl.uniform1f(U("uGlow"), glow);
    gl.uniform1f(U("uRain"), P.rain ?? 0.5);
    gl.uniform3f(U("uSclera"), rig.sclera[0], rig.sclera[1], rig.sclera[2]);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    // ---- pass 2: scene layers in front of her, camera push-in
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, width, height); gl.useProgram(gs.p2); quadAttr(gs.p2);
    U = (n: string) => gl.getUniformLocation(gs.p2, n); unit = 0;
    bind("uPass1", gs.fbTex); bind("uTable", tex.table); bind("uPages", tex.pages); bind("uCover", tex.cover); bind("uInside", tex.inside);
    bind("uArm", tex.arm); bind("uArmSh", tex.arm_shadow); bind("uSoft", tex.soft); bind("uFront", tex.front ?? tex.table); bind("uW2", tex.w2);
    gl.uniform2f(U("uSize"), W, H); gl.uniform1f(U("uZoom"), sf.zoom); gl.uniform2f(U("uZoomC"), scene.zoom_center[0], scene.zoom_center[1]);
    const m3 = (n: string, m: number[] | null) => gl.uniformMatrix3fv(U(n), false, new Float32Array(m ?? I3));
    m3("uHp", sf.pages); m3("uHc", sf.cover); m3("uHs", sf.csh); m3("uA", sf.arm); m3("uAs", sf.armsh);
    gl.uniform1f(U("uPagesOn"), sf.pages ? 1 : 0); gl.uniform1f(U("uCoverOn"), sf.cover ? 1 : 0); gl.uniform1f(U("uCoverFace"), sf.cover_face);
    gl.uniform1f(U("uShK"), sf.csh ? sf.csh_k : 0); gl.uniform1f(U("uArmShK"), sf.armsh_k);
    gl.uniform1f(U("uFlicker"), flicker); gl.uniform1f(U("uGlow"), glow); gl.uniform1f(U("uFrontOn"), tex.front ? 1 : 0);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    if ((P.dust ?? 1) > 0) {
      gl.useProgram(gs.dust); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
      gl.bindBuffer(gl.ARRAY_BUFFER, gs.dbuf); gl.bufferData(gl.ARRAY_BUFFER, dust(st.t, W, H, P.dust_n ?? 60), gl.DYNAMIC_DRAW);
      const la = gl.getAttribLocation(gs.dust, "a"); gl.enableVertexAttribArray(la); gl.vertexAttribPointer(la, 4, gl.FLOAT, false, 0, 0);
      gl.uniform2f(gl.getUniformLocation(gs.dust, "uSize"), W, H);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex.w2); gl.uniform1i(gl.getUniformLocation(gs.dust, "uW2"), 0);
      gl.drawArrays(gl.POINTS, 0, P.dust_n ?? 60);
    }
    gl.finish();
    continueRender(h);
  }, [frame, rig, gs, states]);

  return <canvas ref={canvas} width={width} height={height} style={{ width, height }} />;
};
