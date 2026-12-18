import React from "react";
import { AbsoluteFill, Audio, CalculateMetadataFunction, staticFile } from "remotion";
import { RigPlayerB, type Scene } from "./rig/RigPlayerB";
import type { Track } from "./rig/types";

export type ProtoBProps = { rigDir: string; trackFile: string; sceneFile: string; audioFile: string; track?: Track; scene?: Scene };

// Prototype B: Lotus seated at a table by a rainy window, opening a book. Only the rig and the scene layers move;
// the one shared transform is a subtle camera push-in.
export const ProtoB: React.FC<ProtoBProps> = ({ rigDir, track, scene, audioFile }) => (
  <AbsoluteFill style={{ backgroundColor: "black" }}>
    {track && scene ? <RigPlayerB rigDir={rigDir} track={track} scene={scene} /> : null}
    {audioFile ? <Audio src={staticFile(audioFile)} /> : null}
  </AbsoluteFill>
);

export const calcProtoB: CalculateMetadataFunction<ProtoBProps> = async ({ props }) => {
  const track: Track = await (await fetch(staticFile(props.trackFile))).json();
  const scene: Scene = await (await fetch(staticFile(props.sceneFile))).json();
  return { durationInFrames: Math.round(track.duration_s * track.fps), fps: track.fps, props: { ...props, track, scene } };
};
