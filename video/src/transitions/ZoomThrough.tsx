/**
 * ZoomThrough transition — camera zooms into the outgoing scene
 * then zooms out from the incoming scene. Creates a dramatic
 * "punch through" effect popular in political shorts.
 *
 * Usage with TransitionSeries:
 *   <TransitionSeries.Transition
 *     presentation={zoomThrough()}
 *     timing={springTiming({ durationInFrames: 15 })}
 *   />
 */
import React from "react";
import { AbsoluteFill, interpolate } from "remotion";
import type { TransitionPresentation, TransitionPresentationComponentProps } from "@remotion/transitions";

const ZoomThroughPresentation: React.FC<
  TransitionPresentationComponentProps<Record<string, never>>
> = ({ children, presentationDirection, presentationProgress }) => {
  const isExiting = presentationDirection === "exiting";

  // Exiting scene: zoom in (scale 1 → 2.5) + fade out
  // Entering scene: zoom out (scale 2.5 → 1) + fade in
  const scale = isExiting
    ? interpolate(presentationProgress, [0, 1], [1, 2.5], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      })
    : interpolate(presentationProgress, [0, 1], [2.5, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });

  const opacity = isExiting
    ? interpolate(presentationProgress, [0, 0.5, 1], [1, 0.8, 0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      })
    : interpolate(presentationProgress, [0, 0.5, 1], [0, 0.8, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });

  return (
    <AbsoluteFill
      style={{
        transform: `scale(${scale})`,
        opacity,
      }}
    >
      {children}
    </AbsoluteFill>
  );
};

export function zoomThrough(): TransitionPresentation<Record<string, never>> {
  return {
    component: ZoomThroughPresentation,
    props: {},
  };
}
