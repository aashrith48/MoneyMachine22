/**
 * Branded lower third — persistent channel identity bar at the bottom.
 * Shows channel name and a thin accent-colored strip.
 */
import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { loadFont } from "@remotion/google-fonts/Inter";

const { fontFamily } = loadFont();

interface Props {
  channelName?: string;
  accentColor: string;
}

export const LowerThird: React.FC<Props> = ({
  channelName = "MM22",
  accentColor,
}) => {
  const frame = useCurrentFrame();

  // Slide in from bottom over first 20 frames
  const slideY = interpolate(frame, [10, 30], [40, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const opacity = interpolate(frame, [10, 30], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "absolute",
        bottom: 40,
        right: 40,
        zIndex: 90,
        opacity,
        transform: `translateY(${slideY}px)`,
        display: "flex",
        alignItems: "center",
        gap: 8,
      }}
    >
      {/* Accent dot */}
      <div
        style={{
          width: 8,
          height: 8,
          borderRadius: "50%",
          backgroundColor: accentColor,
          boxShadow: `0 0 6px ${accentColor}80`,
        }}
      />

      {/* Channel name */}
      <div
        style={{
          fontFamily,
          fontSize: 18,
          fontWeight: 600,
          color: "rgba(255, 255, 255, 0.5)",
          letterSpacing: 3,
          textTransform: "uppercase",
        }}
      >
        {channelName}
      </div>
    </div>
  );
};
