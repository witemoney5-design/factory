import React from "react";
import { AbsoluteFill, Audio, CalculateMetadataFunction, staticFile } from "remotion";
import { RigPlayer } from "./rig/RigPlayer";
import type { Track } from "./rig/types";

export type ProtoAProps = { rigDir: string; trackFile: string; audioFile: string; track?: Track };

// Prototype A: Lotus speaks to camera in her room. The whole frame never moves; only the rig does.
export const ProtoA: React.FC<ProtoAProps> = ({ rigDir, track, audioFile }) => (
  <AbsoluteFill style={{ backgroundColor: "black" }}>
    {track ? <RigPlayer rigDir={rigDir} track={track} /> : null}
    {audioFile ? <Audio src={staticFile(audioFile)} /> : null}
  </AbsoluteFill>
);

// the track is re-read at every render (the lip-sync agent may rewrite it in place)
export const calcProtoA: CalculateMetadataFunction<ProtoAProps> = async ({ props }) => {
  const track: Track = await (await fetch(staticFile(props.trackFile))).json();
  return { durationInFrames: Math.ceil(track.duration_s * track.fps), fps: track.fps, props: { ...props, track } };
};
