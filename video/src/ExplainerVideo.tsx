/**
 * Main video composition — assembles scenes with TransitionSeries.
 *
 * Architecture:
 * - TransitionSeries handles scene sequencing + transitions/overlays
 * - Light leak overlays for cinematic transitions between most scenes
 * - Slide/wipe transitions for specific scene types (comparisons, timelines)
 * - Audio layers (voiceover + ducked BGM) sit OUTSIDE TransitionSeries
 * - Film grain, progress bar, captions, lower third overlay everything
 * - Duration computed dynamically from voiceover audio via calculateMetadata
 */
import React from "react";
import {
  AbsoluteFill,
  Audio,
  staticFile,
  useVideoConfig,
} from "remotion";
import {
  TransitionSeries,
  linearTiming,
} from "@remotion/transitions";
import { slide } from "@remotion/transitions/slide";
import { wipe } from "@remotion/transitions/wipe";
import { zoomThrough } from "./transitions/ZoomThrough";
import { LightLeak } from "@remotion/light-leaks";
import { SceneRouter } from "./SceneRouter";
import { Captions } from "./Captions";
import { makeDuckedVolume, deriveVoiceoverSegments } from "./AudioDucking";
import { CameraDrift } from "./components/CameraDrift";
import { FilmGrain } from "./components/FilmGrain";
import { ProgressBar } from "./components/ProgressBar";
import { LowerThird } from "./components/LowerThird";
import type { VideoInputProps, TransitionType, Scene } from "./types";
import { FPS } from "./types";

const LIGHT_LEAK_FRAMES = 20; // ~0.67s overlay (does NOT shorten timeline)
const TRANSITION_FRAMES = 10; // ~0.33s transition (shortens timeline)

/**
 * Determine transition type between scenes.
 * - slide/wipe: use Transition (for specific scene types)
 * - fade/none: use LightLeak overlay (cinematic, default)
 */
function shouldUseLightLeak(transitionType: TransitionType): boolean {
  return transitionType === "fade" || transitionType === "none";
  // "slide", "wipe", and "zoom" use TransitionSeries.Transition
}

function sceneToFrames(scene: Scene): number {
  return Math.max(Math.round(scene.durationSeconds * FPS), FPS);
}

export const ExplainerVideo: React.FC<VideoInputProps> = ({
  scenes,
  captions,
  voiceoverPath,
  backgroundMusicPath,
  accentColor,
}) => {
  const { fps, durationInFrames } = useVideoConfig();

  // Derive voiceover segments for audio ducking
  const voiceoverSegments = deriveVoiceoverSegments(captions);

  // Build ducked volume callback for background music
  const bgMusicVolume = makeDuckedVolume({
    segments: voiceoverSegments,
    totalFrames: durationInFrames,
    fps,
  });

  // Map accent color to light leak hue shift
  // Blue (#3B82F6) → 220, Crimson (#DC2626) → 0, Gold (#F59E0B) → 40
  const hueShift = accentColor === "#DC2626" ? 0
    : accentColor === "#F59E0B" ? 40
    : 220; // Default blue

  return (
    <AbsoluteFill>
      {/* Scene layer with transitions + subtle camera drift */}
      <CameraDrift intensity={2.5}>
      <TransitionSeries>
        {scenes.flatMap((scene, i) => {
          const frameDuration = sceneToFrames(scene);
          const sceneElement = (
            <TransitionSeries.Sequence
              key={`scene-${i}`}
              durationInFrames={frameDuration}
            >
              <SceneRouter scene={scene} accentColor={accentColor} />
            </TransitionSeries.Sequence>
          );

          if (i === scenes.length - 1) return [sceneElement];

          const nextTransition = scenes[i + 1]?.transitionType || "fade";

          // Use light leak overlay for most transitions (cinematic)
          if (shouldUseLightLeak(nextTransition)) {
            return [
              sceneElement,
              <TransitionSeries.Overlay
                key={`overlay-${i}`}
                durationInFrames={LIGHT_LEAK_FRAMES}
              >
                <LightLeak
                  seed={i * 3 + 1}
                  hueShift={hueShift}
                />
              </TransitionSeries.Overlay>,
            ];
          }

          // Use slide/wipe/zoom Transition for specific scene types
          const presentation = nextTransition === "zoom"
            ? zoomThrough() as any
            : nextTransition === "slide"
              ? slide({ direction: "from-left" }) as any
              : wipe({ direction: "from-left" }) as any;

          return [
            sceneElement,
            <TransitionSeries.Transition
              key={`transition-${i}`}
              presentation={presentation}
              timing={linearTiming({ durationInFrames: TRANSITION_FRAMES })}
            />,
          ];
        })}
      </TransitionSeries>
      </CameraDrift>

      {/* Audio layer — voiceover */}
      {voiceoverPath && (
        <Audio src={staticFile(voiceoverPath)} volume={1.0} />
      )}

      {/* Audio layer — background music (ducked) */}
      {backgroundMusicPath && (
        <Audio src={staticFile(backgroundMusicPath)} volume={bgMusicVolume} />
      )}

      {/* Film grain overlay */}
      <FilmGrain opacity={0.05} />

      {/* Progress bar at top */}
      <ProgressBar accentColor={accentColor} />

      {/* Caption overlay */}
      <Captions captions={captions} accentColor={accentColor} />

      {/* Branded lower third */}
      <LowerThird accentColor={accentColor} />
    </AbsoluteFill>
  );
};
