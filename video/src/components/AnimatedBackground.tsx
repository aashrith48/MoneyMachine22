/**
 * Animated gradient background — replaces flat #0A0A0A.
 * Subtle dark gradient that shifts over time, giving depth to every scene.
 */
import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";

interface Props {
  accentColor: string;
  intensity?: number; // 0-1, how visible the gradient is
}

export const AnimatedBackground: React.FC<Props> = ({
  accentColor,
  intensity = 0.15,
}) => {
  const frame = useCurrentFrame();

  // Slowly rotate gradient angle
  const angle = interpolate(frame, [0, 900], [135, 225], {
    extrapolateRight: "extend",
  });

  // Subtle pulse on the accent glow
  const glowOpacity = intensity * (0.8 + 0.2 * Math.sin(frame * 0.03));

  return (
    <AbsoluteFill>
      {/* Base dark */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundColor: "#050508",
        }}
      />

      {/* Animated gradient */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: `linear-gradient(${angle}deg,
            rgba(10, 10, 20, 1) 0%,
            rgba(15, 15, 30, 1) 40%,
            rgba(10, 10, 20, 1) 100%)`,
        }}
      />

      {/* Accent color glow — subtle corner light */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: `radial-gradient(ellipse at 80% 20%, ${accentColor}${Math.round(glowOpacity * 255).toString(16).padStart(2, "0")} 0%, transparent 50%)`,
        }}
      />

      {/* Bottom vignette */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "radial-gradient(ellipse at center, transparent 40%, rgba(0,0,0,0.4) 100%)",
        }}
      />
    </AbsoluteFill>
  );
};