/**
 * ANIMATED_COUNTER scene — big number counting up with context label.
 * Perfect for statistical hooks: "$4.2 TRILLION", "3.2M refugees", "47% decline".
 *
 * Uses spring() for the counting animation and a snap-in entrance for the label.
 * Supports prefix ($ etc) and suffix (%, M, B, T) via dataPoints.
 */
import React from "react";
import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { loadFont } from "@remotion/google-fonts/Inter";
import { AnimatedBackground } from "../components/AnimatedBackground";
import { TEXT_COLOR, type Scene } from "../types";

const { fontFamily } = loadFont();

interface Props {
  scene: Scene;
  accentColor: string;
}

export const AnimatedCounter: React.FC<Props> = ({ scene, accentColor }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Parse counter config from dataPoints
  const dp = scene.dataPoints || {};
  const targetValue = Number(dp["value"] ?? dp["target"] ?? 0);
  const prefix = String(dp["prefix"] ?? "");
  const suffix = String(dp["suffix"] ?? "");
  const decimals = Number(dp["decimals"] ?? 0);
  const label = String(dp["label"] ?? scene.textOverlay ?? "");
  const sublabel = String(dp["sublabel"] ?? "");

  // Count-up animation with spring easing (snappy, overshoots slightly)
  const countSpring = spring({
    frame,
    fps,
    delay: 8,
    config: { damping: 18, stiffness: 80, mass: 0.8 },
  });

  const displayValue = (targetValue * countSpring).toFixed(decimals);

  // Number entrance: scale from 0.6 with spring
  const numberScale = spring({
    frame,
    fps,
    delay: 5,
    config: { damping: 12, stiffness: 200, mass: 0.5 },
  });
  const scale = 0.6 + numberScale * 0.4;

  // Label slides up from below
  const labelY = interpolate(frame, [15, 28], [40, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const labelOpacity = interpolate(frame, [15, 25], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Sublabel appears after label
  const sublabelOpacity = interpolate(frame, [30, 42], [0, 0.7], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Glow pulse on the number
  const glowIntensity = interpolate(
    frame,
    [8, 20, 40],
    [0, 25, 8],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <AbsoluteFill>
      <AnimatedBackground accentColor={accentColor} intensity={0.2} />

      <AbsoluteFill
        style={{
          justifyContent: "center",
          alignItems: "center",
          padding: 80,
        }}
      >
        {/* Counter number */}
        <div
          style={{
            fontFamily,
            fontSize: 120,
            fontWeight: 900,
            color: accentColor,
            textAlign: "center",
            transform: `scale(${scale})`,
            textShadow: `0 0 ${glowIntensity}px ${accentColor}80`,
            letterSpacing: -2,
          }}
        >
          {prefix}{displayValue}{suffix}
        </div>

        {/* Label */}
        <div
          style={{
            fontFamily,
            fontSize: 42,
            fontWeight: 700,
            color: TEXT_COLOR,
            textAlign: "center",
            marginTop: 24,
            opacity: labelOpacity,
            transform: `translateY(${labelY}px)`,
            maxWidth: 800,
          }}
        >
          {label}
        </div>

        {/* Sublabel */}
        {sublabel && (
          <div
            style={{
              fontFamily,
              fontSize: 28,
              fontWeight: 400,
              color: "rgba(255,255,255,0.6)",
              textAlign: "center",
              marginTop: 16,
              opacity: sublabelOpacity,
              maxWidth: 700,
            }}
          >
            {sublabel}
          </div>
        )}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
