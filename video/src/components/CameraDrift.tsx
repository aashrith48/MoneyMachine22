/**
 * CameraDrift — subtle organic camera movement on every frame.
 * Uses noise2D for natural, non-repetitive drift that feels handheld.
 * Wrap any scene content to add 2-3px of organic motion.
 */
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { noise2D } from "@remotion/noise";

interface Props {
  children: React.ReactNode;
  intensity?: number; // pixels of max drift (default 3)
  speed?: number; // animation speed multiplier (default 1)
}

export const CameraDrift: React.FC<Props> = ({
  children,
  intensity = 3,
  speed = 1,
}) => {
  const frame = useCurrentFrame();

  const t = frame * 0.008 * speed;
  const driftX = noise2D("driftX", t, 0) * intensity;
  const driftY = noise2D("driftY", 0, t) * intensity;
  const driftRotate = noise2D("driftR", t, t) * 0.15; // very subtle rotation

  return (
    <AbsoluteFill
      style={{
        transform: `translate(${driftX}px, ${driftY}px) rotate(${driftRotate}deg)`,
      }}
    >
      {children}
    </AbsoluteFill>
  );
};
