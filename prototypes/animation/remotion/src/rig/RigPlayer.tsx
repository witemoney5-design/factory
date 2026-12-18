import React, { useEffect, useMemo, useRef, useState } from "react";
import { continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { DUST_FS, DUST_VS, FS, NSLOTS, VS } from "./shaders";
import { evaluate, noise1 } from "./perf";
import type { Rig, Track } from "./types";

type GLState = { gl: WebGL2RenderingContext; prog: WebGLProgram; dust: WebGLProgram; tex: Record<string, WebGLTexture>; quad: WebGLBuffer; dbuf: WebGLBuffer };

async function bitmap(url: string) {
  const r = await fetch(url); if (!r.ok) throw new Error(`fetch ${url}: ${r.status}`);
  // exact texel values: no premultiplication, no colour management (weight maps live in the alpha channel)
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

// dust motes: deterministic drift in a slow convection current, wrapped inside the frame
function dust(t: number, W: number, H: number, n = 90) {
  const a = new Float32Array(n * 4);
  for (let i = 0; i < n; i++) {
    const r = (k: number) => { const s = Math.sin(i * 91.7 + k * 13.3) * 43758.5453; return s - Math.floor(s); };
    const depth = r(1); // 0 far .. 1 near (near motes are bigger and softer)
    const sp = 6 + 14 * depth;
    let x = r(2) * W + noise1(t * 0.15 + i) * 60 + t * sp * (r(3) - 0.5);
    let y = r(4) * H - t * sp * (0.3 + r(5) * 0.5) + noise1(t * 0.2 + i * 3.3) * 40;
    x = ((x % W) + W) % W; y = ((y % H) + H) % H;
    a.set([x, y, 2 + depth * depth * 9, (0.05 + 0.1 * r(6)) * (1 - depth * 0.5) * (0.7 + 0.3 * noise1(t * 1.3 + i))], i * 4);
  }
  return a;
}

export const RigPlayer: React.FC<{ rigDir: string; track: Track; debug?: boolean }> = ({ rigDir, track }) => {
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
      const prog = compile(gl, VS, FS), dprog = compile(gl, DUST_VS, DUST_FS);
      const files: Record<string, string> = { ...r.layers, ...r.maps };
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
      const quad = gl.createBuffer()!; gl.bindBuffer(gl.ARRAY_BUFFER, quad); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
      const dbuf = gl.createBuffer()!;
      setRig(r); setGs({ gl, prog, dust: dprog, tex, quad, dbuf });
      continueRender(loadHandle);
    })().catch((e) => { console.error(e); throw e; });
  }, []);

  const states = useMemo(() => (rig ? evaluate(track, rig, fps) : null), [rig, track, fps]);

  useEffect(() => {
    if (!rig || !gs || !states) return;
    const h = delayRender("draw " + frame);
    const { gl, prog, tex } = gs; const P = rig.params;
    const st = states[Math.min(frame, states.length - 1)];
    const [W, H] = rig.size;
    gl.viewport(0, 0, width, height); gl.useProgram(prog); gl.disable(gl.BLEND);
    gl.bindBuffer(gl.ARRAY_BUFFER, gs.quad); const lp = gl.getAttribLocation(prog, "p"); gl.enableVertexAttribArray(lp); gl.vertexAttribPointer(lp, 2, gl.FLOAT, false, 0, 0);
    const U = (n: string) => gl.getUniformLocation(prog, n);
    let unit = 0;
    const bind = (name: string, key: string) => { gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, tex[key]); gl.uniform1i(U(name), unit); unit++; };
    bind("uPlate", "plate"); bind("uBody", "body"); bind("uHead", "head"); bind("uW1", "w1"); bind("uW2", "w2"); bind("uW3", "w3"); bind("uW4", "w4");
    const slots = [...st.mouth, ...st.eyes];
    const rects = new Float32Array(NSLOTS * 4), ws = new Float32Array(NSLOTS);
    for (let i = 0; i < NSLOTS; i++) {
      const s = slots[i]; const sp = s && s.id ? rig.sprites[s.id] : null;
      if (sp) { bind(`uS${i}`, "s:" + s.id); rects.set(sp.rect, i * 4); ws[i] = s.w; } else { bind(`uS${i}`, "w4"); ws[i] = 0; }
    }
    gl.uniform4fv(U("uSR"), rects); gl.uniform1fv(U("uSW"), ws);
    gl.uniform2f(U("uSize"), W, H); gl.uniform1f(U("uT"), st.t);
    gl.uniform2f(U("uNeck"), rig.pivots.neck[0], rig.pivots.neck[1]);
    gl.uniform2f(U("uHeadT"), st.headT[0], st.headT[1]);
    gl.uniform2f(U("uHair"), st.hair[0], st.hair[1]);
    gl.uniform2f(U("uCoat"), st.coat[0], st.coat[1]);
    gl.uniform2f(U("uLantern"), st.lantern[0] * P.lantern_px, st.lantern[1] * P.lantern_px);
    gl.uniform2f(U("uGaze"), st.gaze[0] * P.gaze_px, -st.gaze[1] * P.gaze_px * 0.6);
    gl.uniform1f(U("uRoll"), (st.roll * Math.PI) / 180);
    gl.uniform1f(U("uYawPx"), Math.sin((st.yaw * Math.PI) / 180) * P.depth_px);
    gl.uniform1f(U("uPitchPx"), Math.sin((st.pitch * Math.PI) / 180) * P.depth_px);
    gl.uniform1f(U("uJaw"), st.jaw * P.jaw_px);
    gl.uniform1f(U("uBrow"), st.brow * P.brow_px);
    gl.uniform1f(U("uBreath"), st.breath * P.breath_px);
    gl.uniform1f(U("uFlicker"), st.flicker * (P.flicker ?? 1));
    gl.uniform1f(U("uGlow"), st.glow * (P.glow ?? 1));
    gl.uniform1f(U("uRain"), P.rain ?? 0.5);
    gl.uniform3f(U("uSclera"), rig.sclera[0], rig.sclera[1], rig.sclera[2]);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    // dust pass, additive
    if ((P.dust ?? 1) > 0) {
      gl.useProgram(gs.dust); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
      gl.bindBuffer(gl.ARRAY_BUFFER, gs.dbuf); gl.bufferData(gl.ARRAY_BUFFER, dust(st.t, W, H, P.dust_n ?? 90), gl.DYNAMIC_DRAW);
      const la = gl.getAttribLocation(gs.dust, "a"); gl.enableVertexAttribArray(la); gl.vertexAttribPointer(la, 4, gl.FLOAT, false, 0, 0);
      gl.uniform2f(gl.getUniformLocation(gs.dust, "uSize"), W, H);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex.w2); gl.uniform1i(gl.getUniformLocation(gs.dust, "uW2"), 0);
      gl.drawArrays(gl.POINTS, 0, P.dust_n ?? 90);
    }
    gl.finish();
    continueRender(h);
  }, [frame, rig, gs, states]);

  return <canvas ref={canvas} width={width} height={height} style={{ width, height }} />;
};
