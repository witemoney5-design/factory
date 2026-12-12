import React from "react";
import { Composition } from "remotion";
import { MyComposition } from "./Composition";
import { KineticType } from "./styles/KineticType";
import { DataRace } from "./styles/DataRace";
import { GlobeMap } from "./styles/GlobeMap";
import { Generative } from "./styles/Generative";
import { ThreeD } from "./styles/ThreeD";
import { Quiz } from "./styles/Quiz";
import { CodeType } from "./styles/CodeType";
import { Timeline } from "./styles/Timeline";
import { Parallax } from "./styles/Parallax";
import { Audiogram } from "./styles/Audiogram";
import { MascotSheet } from "./mascots/Sheet";
import { MascotEpisode } from "./mascots/Episode";
import { ConceptSheet, ConceptLineup } from "./narrator/Concepts";
import { PlateDemo } from "./story/PlateDemo";
import { LotusEpisode, calcLotus } from "./story/LotusEpisode";
import { Episode, episodeMetadata } from "./story/Episode";
import { CastScreenTest, CastSheet, castMetadata } from "./cast/Comps";
const v = { fps: 30, width: 1080, height: 1920 };
export const RemotionRoot: React.FC = () => (
  <>
    <MyComposition />
    <Composition id="KineticType" component={KineticType} durationInFrames={150} {...v} />
    <Composition id="DataRace" component={DataRace} durationInFrames={240} {...v} />
    <Composition id="GlobeMap" component={GlobeMap} durationInFrames={180} {...v} />
    <Composition id="Generative" component={Generative} durationInFrames={150} {...v} />
    <Composition id="ThreeD" component={ThreeD} durationInFrames={150} {...v} />
    <Composition id="Quiz" component={Quiz} durationInFrames={150} {...v} />
    <Composition id="CodeType" component={CodeType} durationInFrames={150} {...v} />
    <Composition id="Timeline" component={Timeline} durationInFrames={180} {...v} />
    <Composition id="Parallax" component={Parallax} durationInFrames={150} {...v} />
    <Composition id="Audiogram" component={Audiogram} durationInFrames={450} {...v} />
    <Composition id="SheetSepi" component={MascotSheet} durationInFrames={1} fps={30} width={1920} height={1080} defaultProps={{ char: "sepi" as const, title: "Concept A · Sepi the cuttlefish", bg: "#0f2f3a", ink: "#e9fbf8" }} />
    <Composition id="SheetBramble" component={MascotSheet} durationInFrames={1} fps={30} width={1920} height={1080} defaultProps={{ char: "bramble" as const, title: "Concept B · Bramble the pangolin", bg: "#2a1d14", ink: "#f6e8cf" }} />
    <Composition id="SheetGlim" component={MascotSheet} durationInFrames={1} fps={30} width={1920} height={1080} defaultProps={{ char: "glim" as const, title: "Concept C · Glim the spark", bg: "#120f2e", ink: "#fff6dc" }} />
    <Composition id="EpSepi" component={MascotEpisode} durationInFrames={Math.round((0.6 + 13.85 + 1.2) * 30)} {...v} defaultProps={{ char: "sepi" as const }} />
    <Composition id="EpBramble" component={MascotEpisode} durationInFrames={Math.round((1.1 + 13.97 + 1.3) * 30)} {...v} defaultProps={{ char: "bramble" as const }} />
    <Composition id="EpGlim" component={MascotEpisode} durationInFrames={Math.round((0.6 + 11.65 + 1.2) * 30)} {...v} defaultProps={{ char: "glim" as const }} />
    {(["sepi", "bramble", "glim"] as const).map((c) => (
      <React.Fragment key={c}>
        <Composition id={`Cast-${c}`} component={CastScreenTest} durationInFrames={900} {...v} defaultProps={{ char: c }} calculateMetadata={castMetadata} />
        <Composition id={`CastSheet-${c}`} component={CastSheet} durationInFrames={1} fps={30} width={1920} height={1080} defaultProps={{ char: c }} />
      </React.Fragment>
    ))}
      <Composition id="Story-ep01" component={Episode} defaultProps={{ ep: "ep01" }} calculateMetadata={episodeMetadata} durationInFrames={300} {...v} />
      <Composition id="Narrator-keeper" component={ConceptSheet} defaultProps={{ id: "keeper" as const, n: 1 }} durationInFrames={1} fps={30} width={1600} height={1000} />
    <Composition id="Narrator-archivist" component={ConceptSheet} defaultProps={{ id: "archivist" as const, n: 2 }} durationInFrames={1} fps={30} width={1600} height={1000} />
    <Composition id="Narrator-host" component={ConceptSheet} defaultProps={{ id: "host" as const, n: 3 }} durationInFrames={1} fps={30} width={1600} height={1000} />
    <Composition id="Narrator-lineup" component={ConceptLineup} durationInFrames={1} fps={30} width={1600} height={1000} />
      <Composition id="PlateDemo" component={PlateDemo} durationInFrames={360} {...v} />
      <Composition id="LotusEpisode" component={LotusEpisode} durationInFrames={300} {...v} defaultProps={{ id: "scifi-01-tern" }} calculateMetadata={calcLotus} />
  </>
);
