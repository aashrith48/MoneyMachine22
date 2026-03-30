/**
 * DATA_CHART scene — animated bar chart with spring physics.
 * Data points come from scene.dataPoints.items[].
 * Uses spring() for organic bar growth and counting value animation.
 */
import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { loadFont } from "@remotion/google-fonts/Inter";
import { AnimatedBackground } from "../components/AnimatedBackground";
import { TEXT_COLOR, type Scene } from "../types";

const { fontFamily } = loadFont();

interface Props {
  scene: Scene;
  accentColor: string;
}

interface DataPoint {
  label: string;
  value: number;
}

const STAGGER_DELAY = 6; // Frames between each bar animation

export const DataChart: React.FC<Props> = ({ scene, accentColor }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Parse data points from scene
  const dataPoints: DataPoint[] = (() => {
    if (!scene.dataPoints) return [];
    const items = scene.dataPoints["items"];
    if (Array.isArray(items)) return items as DataPoint[];
    return [];
  })();

  const maxValue = Math.max(...dataPoints.map((d) => d.value), 1);
  const barMaxHeight = 650;

  // Title fade in
  const titleOpacity = interpolate(frame, [0, 12], [0, 1], {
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
        {/* Title */}
        <div
          style={{
            fontFamily,
            fontSize: 42,
            fontWeight: 700,
            color: TEXT_COLOR,
            textAlign: "center",
            marginBottom: 50,
            opacity: titleOpacity,
          }}
        >
          {scene.textOverlay || scene.scriptText.slice(0, 60)}
        </div>

        {/* Bar chart */}
        <div
          style={{
            display: "flex",
            alignItems: "flex-end",
            justifyContent: "center",
            gap: 24,
            height: barMaxHeight + 100,
            width: "100%",
            padding: "0 40px",
          }}
        >
          {dataPoints.map((point, i) => {
            // Spring-based bar height for organic feel
            const barProgress = spring({
              frame,
              fps,
              delay: i * STAGGER_DELAY + 8,
              config: { damping: 14, stiffness: 120, mass: 0.6 },
            });

            const barHeight = barProgress * (point.value / maxValue) * barMaxHeight;

            // Counting value animation
            const countProgress = interpolate(
              frame,
              [i * STAGGER_DELAY + 8, i * STAGGER_DELAY + 30],
              [0, 1],
              { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
            );
            const displayValue = Math.round(point.value * countProgress);

            const labelOpacity = interpolate(
              frame,
              [i * STAGGER_DELAY + 15, i * STAGGER_DELAY + 25],
              [0, 1],
              { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
            );

            // Bar glow on entrance
            const glowIntensity = interpolate(
              frame,
              [i * STAGGER_DELAY + 8, i * STAGGER_DELAY + 20, i * STAGGER_DELAY + 35],
              [0, 12, 4],
              { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
            );

            return (
              <div
                key={i}
                style={{
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  flex: 1,
                  maxWidth: 140,
                }}
              >
                {/* Counting value */}
                <div
                  style={{
                    fontFamily,
                    fontSize: 30,
                    fontWeight: 800,
                    color: accentColor,
                    marginBottom: 8,
                    opacity: labelOpacity,
                    textShadow: `0 0 ${glowIntensity}px ${accentColor}60`,
                  }}
                >
                  {displayValue}
                </div>

                {/* Bar with glow */}
                <div
                  style={{
                    width: "80%",
                    height: barHeight,
                    backgroundColor: accentColor,
                    borderRadius: "10px 10px 0 0",
                    minHeight: 4,
                    boxShadow: `0 0 ${glowIntensity}px ${accentColor}40`,
                  }}
                />

                {/* Label */}
                <div
                  style={{
                    fontFamily,
                    fontSize: 24,
                    fontWeight: 600,
                    color: TEXT_COLOR,
                    marginTop: 14,
                    textAlign: "center",
                    opacity: labelOpacity,
                  }}
                >
                  {point.label}
                </div>
              </div>
            );
          })}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
