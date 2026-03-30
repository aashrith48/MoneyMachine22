/**
 * Progress bar — thin accent line at the top that fills over the video duration.
 * Proven retention mechanism: tells viewers "this is short, keep watching."
 */
import React from "react";
import { interpolate, useCurrentFrame, useVideoConfig } from "remotion";

interface Props {
  accentColor: string;
  height?: number;
}

export const ProgressBar: React.FC<Props> = ({
  accentColor,
  height = 4,
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const progress = interpolate(frame, [0, durationInFrames], [0, 100], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        right: 0,
        height,
        zIndex: 100,
        backgroundColor: "rgba(255, 255, 255, 0.1)",
      }}
    >
      <div
        style={{
          width: `${progress}%`,
          height: "100%",
          backgroundColor: accentColor,
          boxShadow: `0 0 8px ${accentColor}80`,
          transition: "none",
        }}
      />
    </div>
  );
};