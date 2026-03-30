/**
 * QUOTE_CARD scene — styled attribution quote.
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

export const QuoteCard: React.FC<Props> = ({ scene, accentColor }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const quoteText = scene.textOverlay || scene.scriptText;
  const { fontSize: fittedQuoteSize } = fitText({
    text: quoteText,
    withinWidth: 750,
    fontFamily,
    fontWeight: "600",
  });
  const quoteFontSize = Math.min(48, Math.max(32, fittedQuoteSize));

  const quoteScale = spring({ frame, fps, config: { damping: 14, mass: 0.6 } });
  const lineWidth = interpolate(frame, [5, 25], [0, 6], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const attributionOpacity = interpolate(frame, [20, 35], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill>
      <AnimatedBackground accentColor={accentColor} intensity={0.1} />
      <AbsoluteFill
        style={{
          justifyContent: "center",
          alignItems: "center",
          padding: 80,
        }}
      >
        <div style={{ display: "flex", maxWidth: 900 }}>
          {/* Left accent bar */}
          <div
            style={{
              width: lineWidth,
              backgroundColor: accentColor,
              borderRadius: 3,
              marginRight: 30,
              flexShrink: 0,
              boxShadow: `0 0 8px ${accentColor}60`,
            }}
          />

          <div>
            {/* Quote mark */}
            <div
              style={{
                fontFamily,
                fontSize: 120,
                fontWeight: 900,
                color: accentColor,
                lineHeight: 0.6,
                opacity: 0.5,
              }}
            >
              {"\u201C"}
            </div>

            {/* Quote text — auto-fitted */}
            <div
              style={{
                fontFamily,
                fontSize: quoteFontSize,
                fontWeight: 600,
                color: TEXT_COLOR,
                lineHeight: 1.4,
                fontStyle: "italic",
                transform: `scale(${quoteScale})`,
              }}
            >
              {scene.textOverlay || scene.scriptText}
            </div>

            {/* Attribution */}
            <div
              style={{
                fontFamily,
                fontSize: 28,
                fontWeight: 400,
                color: "#888",
                marginTop: 30,
                opacity: attributionOpacity,
              }}
            >
              {scene.visualDescription && `\u2014 ${scene.visualDescription}`}
            </div>
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
