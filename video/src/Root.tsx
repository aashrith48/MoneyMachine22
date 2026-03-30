/**
 * Remotion Root — registers the ExplainerVideo composition.
 *
 * calculateMetadata computes dynamic duration from scene data.
 * Total frames = sum of scene durations MINUS transition overlaps.
 */
import React from "react";
import { Composition } from "remotion";
import { ExplainerVideo } from "./ExplainerVideo";
import OilCrisisVideo from "./compositions/oil-on-track-for-record-monthly-surge-as-iran-war-disrupts";
import DualChokepointVideo from "./compositions/houthis-open-new-front-in-iran-war-will-yemeni-group-block";
import BottleneckVideo from "./compositions/what-the-houthis-entry-into-the-iran-war-means-for-the";
import type { VideoInputProps } from "./types";
import { FPS, WIDTH, HEIGHT, ACCENT_COLORS } from "./types";

// Transitions (slide/wipe) shorten timeline; Overlays (light leaks) do NOT
const TRANSITION_FRAMES = 10;

const calculateMetadata = async ({ props }: { props: VideoInputProps }) => {
  const { scenes } = props;

  // Sum scene durations in frames
  const totalSceneFrames = scenes.reduce(
    (sum, scene) => sum + Math.max(Math.round(scene.durationSeconds * FPS), FPS),
    0
  );

  // Only slide/wipe transitions shorten the timeline. Light leak overlays do not.
  let transitionOverlap = 0;
  for (let i = 1; i < scenes.length; i++) {
    const t = scenes[i].transitionType;
    if (t === "slide" || t === "wipe") {
      transitionOverlap += TRANSITION_FRAMES;
    }
    // "fade" and "none" use LightLeak overlay — no timeline shortening
  }
  const totalFrames = totalSceneFrames - transitionOverlap;

  return {
    durationInFrames: Math.max(totalFrames, FPS),
    width: WIDTH,
    height: HEIGHT,
    fps: FPS,
    props,
  };
};

// Default props for Remotion Studio preview
const defaultProps: VideoInputProps = {
  scenes: [
    {
      sceneNumber: 1,
      type: "TITLE_CARD",
      startSeconds: 0,
      durationSeconds: 5,
      scriptText: "The EU just dropped its biggest sanctions package yet.",
      textOverlay: "EU SANCTIONS ESCALATE",
      visualDescription: "BREAKING DOWN THE NEWS",
      transitionType: "fade",
    },
    {
      sceneNumber: 2,
      type: "KINETIC_TEXT",
      startSeconds: 5,
      durationSeconds: 10,
      scriptText:
        "For months, Europe has been locked in a standoff with Russia over gas supplies.",
      textOverlay: "",
      visualDescription: "",
      transitionType: "fade",
    },
    {
      sceneNumber: 3,
      type: "KINETIC_TEXT",
      startSeconds: 15,
      durationSeconds: 5,
      scriptText: "Follow for more breakdowns like this.",
      textOverlay: "",
      visualDescription: "",
      transitionType: "fade",
    },
  ],
  captions: [],
  voiceoverPath: "",
  accentColor: ACCENT_COLORS.blue,
};

// Calculate duration from voiceover captions for custom compositions
const calculateCaptionBasedMetadata = async ({
  props,
}: {
  props: { captions: Array<{ endMs: number }>; [key: string]: unknown };
}) => {
  const { captions } = props;
  let totalFrames = 81 * FPS; // Default ~81s for this story

  if (captions && captions.length > 0) {
    const lastCaption = captions[captions.length - 1];
    totalFrames = Math.ceil((lastCaption.endMs / 1000) * FPS) + FPS; // +1s buffer
  }

  return {
    durationInFrames: Math.max(totalFrames, FPS),
    width: WIDTH,
    height: HEIGHT,
    fps: FPS,
    props,
  };
};

// Houthi Dual Chokepoint story metadata
const calculateDualChokepointMetadata = async ({
  props,
}: {
  props: { captions: Array<{ endMs: number }>; [key: string]: unknown };
}) => {
  const { captions } = props;
  let totalFrames = 74 * FPS; // Default ~74s for this story

  if (captions && captions.length > 0) {
    const lastCaption = captions[captions.length - 1];
    totalFrames = Math.ceil((lastCaption.endMs / 1000) * FPS) + FPS;
  }

  return {
    durationInFrames: Math.max(totalFrames, FPS),
    width: WIDTH,
    height: HEIGHT,
    fps: FPS,
    props,
  };
};

// Bottleneck story metadata
const calculateBottleneckMetadata = async ({
  props,
}: {
  props: { captions: Array<{ endMs: number }>; [key: string]: unknown };
}) => {
  const { captions } = props;
  let totalFrames = 86 * FPS; // Default ~86s for this story

  if (captions && captions.length > 0) {
    const lastCaption = captions[captions.length - 1];
    totalFrames = Math.ceil((lastCaption.endMs / 1000) * FPS) + FPS;
  }

  return {
    durationInFrames: Math.max(totalFrames, FPS),
    width: WIDTH,
    height: HEIGHT,
    fps: FPS,
    props,
  };
};

const bottleneckDefaultProps = {
  scenes: [],
  captions: [],
  voiceoverPath:
    "what-the-houthis-entry-into-the-iran-war-means-for-the-voiceover.mp3",
  accentColor: "#DC2626",
};

const dualChokepointDefaultProps = {
  scenes: [],
  captions: [],
  voiceoverPath:
    "houthis-open-new-front-in-iran-war-will-yemeni-group-block-voiceover.mp3",
  accentColor: "#DC2626",
};

const oilCrisisDefaultProps = {
  scenes: [],
  captions: [],
  voiceoverPath:
    "oil-on-track-for-record-monthly-surge-as-iran-war-disrupts-voiceover.mp3",
  accentColor: "#DC2626",
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="ExplainerVideo"
        component={ExplainerVideo as any}
        defaultProps={defaultProps}
        calculateMetadata={calculateMetadata as any}
      />
      <Composition
        id="OilCrisis2026"
        component={OilCrisisVideo as any}
        defaultProps={oilCrisisDefaultProps}
        calculateMetadata={calculateCaptionBasedMetadata as any}
      />
      <Composition
        id="DualChokepoint2026"
        component={DualChokepointVideo as any}
        defaultProps={dualChokepointDefaultProps}
        calculateMetadata={calculateDualChokepointMetadata as any}
      />
      <Composition
        id="Bottleneck2026"
        component={BottleneckVideo as any}
        defaultProps={bottleneckDefaultProps}
        calculateMetadata={calculateBottleneckMetadata as any}
      />
    </>
  );
};
