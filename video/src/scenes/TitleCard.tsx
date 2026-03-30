/**
 * TITLE_CARD scene — bold headline with animated gradient background.
 * First frame must grab — text visible immediately, no spring-from-zero.
 */
import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { loadFont } from "@remotion/google-fonts/Inter";
import { fitText } from "@remotion/layout-utils";
import { AnimatedBackground } from "../components/AnimatedBackground";
import { TEXT_COLOR, type Scene } from "../types";

const { fontFamily } = loadFont();

interface Props {
  scene: Scene;
  accentColor: string;
}

export const TitleCard: React.FC<Props> = ({ scene, accentColor }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Title enters with snappy spring — visible from frame 0, punchy overshoot
  const titleSpring = spring({ frame, fps, config: { damping: 12, stiffness: 200, mass: 0.3 } });
  const titleScale = 0.85 + titleSpring * 0.15;

  // Accent line slams in fast
  const lineWidth = interpolate(frame, [2, 15], [0, 500], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const lineGlow = interpolate(frame, [2, 8, 20], [0, 20, 6], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Subtitle fades in
  const subtitleOpacity = interpolate(frame, [18, 30], [0, 0.8], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Subtle text shadow pulse for emphasis
  const glowIntensity = 2 + Math.sin(frame * 0.08) * 1;

  return (
    <AbsoluteFill>
      <AnimatedBackground accentColor={accentColor} intensity={0.2} />

      <AbsoluteFill
        style={{
          justifyContent: "center",
          alignItems: "center",
          padding: 60,
        }}
      >
        {/* Accent line */}
        <div
          style={{
            width: lineWidth,
            height: 4,
            backgroundColor: accentColor,
            marginBottom: 40,
            borderRadius: 2,
            boxShadow: `0 0 ${lineGlow}px ${accentColor}`,
          }}
        />

        {/* Title — auto-fitted, visible from frame 0 */}
        {(() => {
          const titleText = scene.textOverlay || scene.scriptText;
          const maxWidth = 920;
          // Auto-fit: find optimal font size, capped between 42-72px
          const { fontSize: fittedSize } = fitText({
            text: titleText,
            withinWidth: maxWidth,
            fontFamily,
            fontWeight: "900",
          });
          const titleFontSize = Math.min(72, Math.max(42, fittedSize));

          return (
            <div
              style={{
                fontFamily,
                fontSize: titleFontSize,
                fontWeight: 900,
                color: TEXT_COLOR,
                textAlign: "center",
                lineHeight: 1.12,
                transform: `scale(${titleScale})`,
                maxWidth,
                textShadow: `0 0 ${glowIntensity}px rgba(255,255,255,0.3)`,
              }}
            >
              {titleText}
            </div>
          );
        })()}

        {/* Subtitle */}
        <div
          style={{
            fontFamily,
            fontSize: 24,
            fontWeight: 500,
            color: accentColor,
            textAlign: "center",
            marginTop: 32,
            opacity: subtitleOpacity,
            letterSpacing: 4,
            textTransform: "uppercase",
          }}
        >
          BREAKING DOWN THE NEWS
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
