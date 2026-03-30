/**
 * TIMELINE scene — horizontal scrolling event timeline.
 */
import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { loadFont } from "@remotion/google-fonts/Inter";
import { TEXT_COLOR, type Scene } from "../types";
import { AnimatedBackground } from "../components/AnimatedBackground";

const { fontFamily } = loadFont();

interface Props {
  scene: Scene;
  accentColor: string;
}

interface TimelineEvent {
  date: string;
  text: string;
}

export const Timeline: React.FC<Props> = ({ scene, accentColor }) => {
  const frame = useCurrentFrame();

  const events: TimelineEvent[] = (() => {
    if (!scene.dataPoints) return [];
    const items = scene.dataPoints["events"];
    if (Array.isArray(items)) return items as TimelineEvent[];
    return [];
  })();

  // Scroll the timeline from right to left
  const scrollX = interpolate(
    frame,
    [0, scene.durationSeconds * 30],
    [200, -events.length * 300],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <AbsoluteFill>
      <AnimatedBackground accentColor={accentColor} intensity={0.1} />
      <AbsoluteFill
        style={{
          justifyContent: "center",
          overflow: "hidden",
        }}
      >
      {/* Title */}
      <div
        style={{
          position: "absolute",
          top: 300,
          width: "100%",
          fontFamily,
          fontSize: 40,
          fontWeight: 700,
          color: TEXT_COLOR,
          textAlign: "center",
        }}
      >
        {scene.textOverlay}
      </div>

      {/* Timeline track */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          position: "absolute",
          top: "50%",
          left: scrollX,
          transform: "translateY(-50%)",
          gap: 0,
        }}
      >
        {events.map((event, i) => {
          const dotOpacity = interpolate(
            frame,
            [i * 10, i * 10 + 15],
            [0, 1],
            { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
          );

          return (
            <div
              key={i}
              style={{
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                width: 300,
                opacity: dotOpacity,
              }}
            >
              <div
                style={{
                  fontFamily,
                  fontSize: 26,
                  fontWeight: 600,
                  color: accentColor,
                  marginBottom: 12,
                }}
              >
                {event.date}
              </div>

              {/* Dot */}
              <div
                style={{
                  width: 16,
                  height: 16,
                  borderRadius: "50%",
                  backgroundColor: accentColor,
                  marginBottom: 12,
                }}
              />

              {/* Line */}
              {i < events.length - 1 && (
                <div
                  style={{
                    position: "absolute",
                    top: "50%",
                    left: i * 300 + 150,
                    width: 300,
                    height: 2,
                    backgroundColor: "#333",
                    transform: "translateY(-50%)",
                  }}
                />
              )}

              <div
                style={{
                  fontFamily,
                  fontSize: 28,
                  fontWeight: 400,
                  color: TEXT_COLOR,
                  textAlign: "center",
                  maxWidth: 260,
                }}
              >
                {event.text}
              </div>
            </div>
          );
        })}
      </div>

      {/* Script text at bottom */}
      <div
        style={{
          position: "absolute",
          bottom: 200,
          width: "100%",
          fontFamily,
          fontSize: 28,
          color: TEXT_COLOR,
          textAlign: "center",
          padding: "0 60px",
        }}
      >
        {scene.scriptText}
      </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
