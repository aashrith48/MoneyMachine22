/**
 * GlassPanel — frosted glass card for stat overlays and info panels.
 * Glassmorphism effect using backdrop-filter (works in Remotion's Chromium renderer).
 *
 * Usage:
 *   <GlassPanel accentColor="#DC2626">
 *     <h1>$4.2 Trillion</h1>
 *     <p>Global trade at risk</p>
 *   </GlassPanel>
 */
import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

interface Props {
  children: React.ReactNode;
  accentColor?: string;
  delay?: number; // frames before entrance
  width?: number | string;
}

export const GlassPanel: React.FC<Props> = ({
  children,
  accentColor = "#3B82F6",
  delay = 0,
  width = "auto",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Snap-in entrance from below
  const entranceSpring = spring({
    frame,
    fps,
    delay,
    config: { damping: 14, stiffness: 180, mass: 0.4 },
  });
  const translateY = interpolate(entranceSpring, [0, 1], [60, 0]);
  const opacity = entranceSpring;

  return (
    <div
      style={{
        width,
        padding: "28px 36px",
        borderRadius: 20,
        backgroundColor: "rgba(255, 255, 255, 0.06)",
        backdropFilter: "blur(16px)",
        WebkitBackdropFilter: "blur(16px)",
        border: `1px solid rgba(255, 255, 255, 0.1)`,
        boxShadow: `0 8px 32px rgba(0, 0, 0, 0.3), inset 0 1px 0 rgba(255, 255, 255, 0.05)`,
        transform: `translateY(${translateY}px)`,
        opacity,
        // Subtle accent glow on the border
        borderTop: `1px solid ${accentColor}30`,
      }}
    >
      {children}
    </div>
  );
};
