/**
 * Audio ducking utility — ducks background music under voiceover.
 *
 * Voiceover: volume 1.0
 * Background music: base 0.35, ducked to 0.08 under speech
 * Ramp: 10 frames (~0.33s) smooth transitions
 * Global fade-in (60 frames) and fade-out (90 frames)
 */
import { interpolate } from "remotion";

interface VoiceoverSegment {
  startMs: number;
  endMs: number;
}

interface DuckingConfig {
  segments: VoiceoverSegment[];
  totalFrames: number;
  fps: number;
  baseVolume?: number;
  duckTo?: number;
  rampFrames?: number;
  fadeInFrames?: number;
  fadeOutFrames?: number;
}

export function makeDuckedVolume(config: DuckingConfig): (frame: number) => number {
  const {
    segments,
    totalFrames,
    fps,
    baseVolume = 0.35,
    duckTo = 0.08,
    rampFrames = 10,
    fadeInFrames = 60,
    fadeOutFrames = 90,
  } = config;

  return (frame: number): number => {
    // Global fade in/out envelope
    const fadeIn = interpolate(frame, [0, fadeInFrames], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    const fadeOut = interpolate(
      frame,
      [totalFrames - fadeOutFrames, totalFrames],
      [1, 0],
      { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
    );

    // Calculate ducking factor (1 = no duck, 0 = fully ducked)
    let duckFactor = 1;
    const currentTimeMs = (frame / fps) * 1000;

    for (const seg of segments) {
      const segStartFrame = (seg.startMs / 1000) * fps;
      const segEndFrame = (seg.endMs / 1000) * fps;

      if (
        frame >= segStartFrame - rampFrames &&
        frame <= segEndFrame + rampFrames
      ) {
        const rampDown = interpolate(
          frame,
          [segStartFrame - rampFrames, segStartFrame],
          [1, 0],
          { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
        );
        const rampUp = interpolate(
          frame,
          [segEndFrame, segEndFrame + rampFrames],
          [0, 1],
          { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
        );

        let segDuck: number;
        if (frame < segStartFrame) {
          segDuck = rampDown;
        } else if (frame > segEndFrame) {
          segDuck = rampUp;
        } else {
          segDuck = 0;
        }

        duckFactor = Math.min(duckFactor, segDuck);
      }
    }

    const volume = duckTo + (baseVolume - duckTo) * duckFactor;
    return volume * Math.min(fadeIn, fadeOut);
  };
}

/**
 * Derive voiceover segments from caption words.
 * Groups consecutive words into speech segments with small gaps merged.
 */
export function deriveVoiceoverSegments(
  captions: Array<{ startMs: number; endMs: number }>,
  gapThresholdMs: number = 500
): VoiceoverSegment[] {
  if (captions.length === 0) return [];

  const segments: VoiceoverSegment[] = [];
  let currentStart = captions[0].startMs;
  let currentEnd = captions[0].endMs;

  for (let i = 1; i < captions.length; i++) {
    if (captions[i].startMs - currentEnd > gapThresholdMs) {
      segments.push({ startMs: currentStart, endMs: currentEnd });
      currentStart = captions[i].startMs;
    }
    currentEnd = captions[i].endMs;
  }

  segments.push({ startMs: currentStart, endMs: currentEnd });
  return segments;
}
