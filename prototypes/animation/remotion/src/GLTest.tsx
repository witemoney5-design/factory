import React, { useEffect, useRef } from "react";
import { AbsoluteFill, useCurrentFrame, delayRender, continueRender } from "remotion";
export const GLTest: React.FC = () => {
  const ref = useRef<HTMLCanvasElement>(null);
  const frame = useCurrentFrame();
  useEffect(() => {
    const h = delayRender("gl");
    const gl = ref.current!.getContext("webgl2", { preserveDrawingBuffer: true })!;
    const vs = `#version 300 es
in vec2 p; out vec2 uv; void main(){ uv=p*.5+.5; gl_Position=vec4(p,0,1);}`;
    const fs = `#version 300 es
precision highp float; in vec2 uv; out vec4 o; uniform float t;
void main(){ float s=0.; for(int i=0;i<20;i++){ s+=sin(uv.x*float(i)*10.+t)*cos(uv.y*13.+float(i)); } o=vec4(.5+.5*sin(s),uv,1);}`;
    const mk = (type: number, src: string) => { const s = gl.createShader(type)!; gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) || ""); return s; };
    const pr = gl.createProgram()!; gl.attachShader(pr, mk(gl.VERTEX_SHADER, vs)); gl.attachShader(pr, mk(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(pr); gl.useProgram(pr);
    const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(pr, "p"); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    gl.uniform1f(gl.getUniformLocation(pr, "t"), frame / 10);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.finish();
    console.log("renderer", gl.getParameter(gl.RENDERER), gl.getParameter(gl.MAX_TEXTURE_SIZE));
    continueRender(h);
  }, [frame]);
  return <AbsoluteFill><canvas ref={ref} width={1080} height={1920} /></AbsoluteFill>;
};
