/**
 * Film grain overlay — adds cinematic texture to every frame.
 * Uses @remotion/noise for procedural noise generation.
 */
import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { noise2D } from "@remotion/noise";

interface Props {
  opacity?: number;
  speed?: number;
}

export const FilmGrain: React.FC<Props> = ({
  opacity = 0.06,
  speed = 1,
}) => {
  const frame = useCurrentFrame();

  // Generate a noise-based grain pattern that changes every frame
  const grainStyle = useMemo(() => {
    // Use frame as seed for varying grain
    const seed = frame * speed;
    const offsetX = noise2D("grainX", seed * 0.1, 0) * 100;
    const offsetY = noise2D("grainY", 0, seed * 0.1) * 100;

    return {
      position: "absolute" as const,
      inset: 0,
      opacity,
      backgroundImage: `url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='1'/%3E%3C/svg%3E")`,
      backgroundSize: "256px 256px",
      backgroundPosition: `${offsetX}px ${offsetY}px`,
      mixBlendMode: "overlay" as const,
      pointerEvents: "none" as const,
    };
  }, [frame, opacity, speed]);

  return <div style={grainStyle} />;
};