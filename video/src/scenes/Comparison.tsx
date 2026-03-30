/**
 * COMPARISON scene — side-by-side stats or entities.
 */
import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { loadFont } from "@remotion/google-fonts/Inter";
import { TEXT_COLOR, type Scene } from "../types";
import { AnimatedBackground } from "../components/AnimatedBackground";

const { fontFamily } = loadFont();

interface Props {
  scene: Scene;
  accentColor: string;
}

interface ComparisonSide {
  label: string;
  value: string;
  subtitle?: string;
}

export const Comparison: React.FC<Props> = ({ scene, accentColor }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const sides: ComparisonSide[] = (() => {
    if (!scene.dataPoints) return [{ label: "A", value: "?" }, { label: "B", value: "?" }];
    const items = scene.dataPoints["sides"];
    if (Array.isArray(items) && items.length >= 2) return items as ComparisonSide[];
    return [{ label: "A", value: "?" }, { label: "B", value: "?" }];
  })();

  const leftSlide = spring({ frame, fps, config: { damping: 15 } });
  const rightSlide = spring({ frame: Math.max(0, frame - 8), fps, config: { damping: 15 } });
  const vsOpacity = interpolate(frame, [15, 25], [0, 1], {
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
          padding: 60,
        }}
      >
      {/* Title */}
      <div
        style={{
          fontFamily,
          fontSize: 36,
          fontWeight: 700,
          color: TEXT_COLOR,
          textAlign: "center",
          marginBottom: 60,
          position: "absolute",
          top: 300,
        }}
      >
        {scene.textOverlay}
      </div>

      <div style={{ display: "flex", width: "100%", justifyContent: "center", gap: 40 }}>
        {/* Left side */}
        <div
          style={{
            flex: 1,
            textAlign: "center",
            transform: `translateX(${(1 - leftSlide) * -200}px)`,
            opacity: leftSlide,
          }}
        >
          <div style={{ fontFamily, fontSize: 32, fontWeight: 600, color: accentColor, marginBottom: 20 }}>
            {sides[0]?.label}
          </div>
          <div style={{ fontFamily, fontSize: 80, fontWeight: 900, color: TEXT_COLOR }}>
            {sides[0]?.value}
          </div>
          {sides[0]?.subtitle && (
            <div style={{ fontFamily, fontSize: 24, color: "#888", marginTop: 12 }}>
              {sides[0].subtitle}
            </div>
          )}
        </div>

        {/* VS divider */}
        <div
          style={{
            fontFamily,
            fontSize: 48,
            fontWeight: 900,
            color: accentColor,
            opacity: vsOpacity,
            alignSelf: "center",
          }}
        >
          VS
        </div>

        {/* Right side */}
        <div
          style={{
            flex: 1,
            textAlign: "center",
            transform: `translateX(${(1 - rightSlide) * 200}px)`,
            opacity: rightSlide,
          }}
        >
          <div style={{ fontFamily, fontSize: 32, fontWeight: 600, color: accentColor, marginBottom: 20 }}>
            {sides[1]?.label}
          </div>
          <div style={{ fontFamily, fontSize: 80, fontWeight: 900, color: TEXT_COLOR }}>
            {sides[1]?.value}
          </div>
          {sides[1]?.subtitle && (
            <div style={{ fontFamily, fontSize: 24, color: "#888", marginTop: 12 }}>
              {sides[1].subtitle}
            </div>
          )}
        </div>
      </div>

      {/* Script text */}
      <div
        style={{
          position: "absolute",
          bottom: 200,
          fontFamily,
          fontSize: 28,
          color: TEXT_COLOR,
          textAlign: "center",
          padding: "0 60px",
        }}
      >
        {scene.scriptText}
      </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
