/**
 * KINETIC_TEXT scene — word-by-word text animation with scale-pop and emphasis.
 * Default fallback scene type. Most robust, no external assets needed.
 *
 * Upgrades from basic version:
 * - Scale-pop: words enter at 120% and snap to 100%
 * - Color pulse: key words flash accent then settle to white
 * - Slide-up: text block shifts up as new words appear
 * - Animated background instead of flat black
 */
import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { loadFont } from "@remotion/google-fonts/Inter";
import { AnimatedBackground } from "../components/AnimatedBackground";
import { TEXT_COLOR, type Scene } from "../types";

const { fontFamily } = loadFont();

interface Props {
  scene: Scene;
  accentColor: string;
}

// Words that get accent-colored emphasis (common in news)
const EMPHASIS_PATTERNS = /^(not|never|but|however|billion|million|trillion|war|crisis|breaking|critical|nuclear|sanctions|unprecedented|first|last|largest|deadliest)$/i;

export const KineticText: React.FC<Props> = ({ scene, accentColor }) => {
  const frame = useCurrentFrame();
  const words = scene.scriptText.split(/\s+/).filter(Boolean);
  const totalFrames = scene.durationSeconds * 30;
  const framesPerWord = totalFrames / Math.max(words.length, 1);

  // Calculate how many words are visible — for slide-up effect
  const visibleCount = Math.min(
    words.length,
    Math.floor(frame / framesPerWord) + 1
  );

  // Slide the whole block up slightly as more words appear
  const slideUp = interpolate(
    visibleCount,
    [0, words.length],
    [30, -20],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <AbsoluteFill>
      <AnimatedBackground accentColor={accentColor} intensity={0.12} />

      <AbsoluteFill
        style={{
          justifyContent: "center",
          alignItems: "center",
          padding: 70,
          transform: `translateY(${slideUp}px)`,
        }}
      >
        <div
          style={{
            fontFamily,
            fontSize: 68,
            fontWeight: 800,
            color: TEXT_COLOR,
            textAlign: "center",
            lineHeight: 1.25,
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "center",
            gap: 14,
            maxWidth: 950,
          }}
        >
          {words.map((word, i) => {
            const wordStart = i * framesPerWord;
            const wordAge = frame - wordStart;

            // Opacity: quick fade in
            const opacity = interpolate(
              wordAge,
              [0, 5],
              [0, 1],
              { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
            );

            // Scale-pop: enter at 1.2x, snap to 1.0x with overshoot
            const scale = interpolate(
              wordAge,
              [0, 3, 8],
              [1.25, 1.05, 1.0],
              { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
            );

            // Y offset: slide up slightly on entry
            const y = interpolate(
              wordAge,
              [0, 6],
              [12, 0],
              { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
            );

            // Emphasis: every 4th word OR pattern-matched words get accent color
            const isEmphasis = i % 4 === 2 || EMPHASIS_PATTERNS.test(word.replace(/[^a-zA-Z]/g, ""));

            // Color pulse: emphasis words flash bright then settle
            const colorProgress = interpolate(
              wordAge,
              [0, 6, 15],
              [0, 1, 0.7],
              { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
            );

            const color = isEmphasis
              ? wordAge < 15 ? accentColor : accentColor
              : TEXT_COLOR;

            const textShadow = isEmphasis && wordAge < 12
              ? `0 0 12px ${accentColor}80`
              : "none";

            return (
              <span
                key={i}
                style={{
                  opacity,
                  transform: `scale(${scale}) translateY(${y}px)`,
                  color,
                  display: "inline-block",
                  textShadow,
                }}
              >
                {word}
              </span>
            );
          })}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
