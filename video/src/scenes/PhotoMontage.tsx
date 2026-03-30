/**
 * PHOTO_MONTAGE scene — Ken Burns effect on photos.
 * Uses <Img> from remotion (not native <img>) for load sync.
 */
import React from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { loadFont } from "@remotion/google-fonts/Inter";
import { BG_COLOR, TEXT_COLOR, type Scene } from "../types";

const { fontFamily } = loadFont();

interface Props {
  scene: Scene;
  accentColor: string;
}

export const PhotoMontage: React.FC<Props> = ({ scene, accentColor }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const totalFrames = scene.durationSeconds * 30;

  // Pop-up entrance: photo slides up from bottom with spring
  const entranceSpring = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 180, mass: 0.5 },
  });
  const entranceY = interpolate(entranceSpring, [0, 1], [120, 0]);

  // Ken Burns: slow zoom in + slight pan (starts after entrance)
  const scale = interpolate(frame, [0, totalFrames], [1.05, 1.2], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const translateX = interpolate(frame, [0, totalFrames], [0, -25], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Caption snaps in (not fade)
  const captionSpring = spring({
    frame,
    fps,
    delay: 10,
    config: { damping: 14, stiffness: 200, mass: 0.4 },
  });
  const captionY = interpolate(captionSpring, [0, 1], [30, 0]);
  const captionOpacity = captionSpring;

  // stockSearchQuery is repurposed to hold the staticFile filename after asset generation
  const imageFile = scene.stockSearchQuery;
  const hasImage = imageFile && !imageFile.includes(" "); // Skip raw search queries (contain spaces)

  return (
    <AbsoluteFill style={{ backgroundColor: BG_COLOR }}>
      {/* Photo with pop-up entrance + Ken Burns */}
      {hasImage ? (
        <div
          style={{
            width: "100%",
            height: "100%",
            overflow: "hidden",
            position: "absolute",
            transform: `translateY(${entranceY}px)`,
          }}
        >
          <Img
            src={staticFile(imageFile)}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              transform: `scale(${scale}) translateX(${translateX}px)`,
            }}
          />
          {/* Dark overlay for text readability */}
          <div
            style={{
              position: "absolute",
              inset: 0,
              background: "linear-gradient(transparent 40%, rgba(0,0,0,0.8) 100%)",
            }}
          />
        </div>
      ) : (
        // Fallback: gradient background if no image
        <div
          style={{
            width: "100%",
            height: "100%",
            background: `linear-gradient(135deg, ${BG_COLOR} 0%, #1a1a2e 100%)`,
            position: "absolute",
          }}
        />
      )}

      {/* Caption overlay — snaps in from below */}
      <div
        style={{
          position: "absolute",
          bottom: 200,
          width: "100%",
          padding: "0 60px",
          opacity: captionOpacity,
          transform: `translateY(${captionY}px)`,
        }}
      >
        <div
          style={{
            fontFamily,
            fontSize: 36,
            fontWeight: 700,
            color: TEXT_COLOR,
            textAlign: "center",
            lineHeight: 1.3,
          }}
        >
          {scene.scriptText}
        </div>
      </div>
    </AbsoluteFill>
  );
};
