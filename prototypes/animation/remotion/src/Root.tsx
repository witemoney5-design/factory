import React from "react";
import { Composition } from "remotion";
import { GLTest } from "./GLTest";
import { ProtoA, calcProtoA } from "./ProtoA";
export const RemotionRoot: React.FC = () => (
  <>
    <Composition id="GLTest" component={GLTest} durationInFrames={10} fps={30} width={1080} height={1920} />
    <Composition id="ProtoA" component={ProtoA} durationInFrames={450} fps={30} width={1080} height={1920}
      defaultProps={{ rigDir: "protoA/rig", trackFile: "protoA/track.json", audioFile: "protoA/audio/narration.wav" }} calculateMetadata={calcProtoA} />
  </>
);
