/**
 * TikTok-style animated captions synced to voiceover timestamps.
 * Uses @remotion/captions for word-level subtitle grouping.
 *
 * Key rules:
 * - Leading whitespace is mandatory (first word = no space, all others = leading space)
 * - Post-process: merge zero-duration pages backwards
 * - combineTokensWithinMilliseconds: 1200-1500ms for news explainer pacing
 */
import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { createTikTokStyleCaptions } from "@remotion/captions";
import { loadFont } from "@remotion/google-fonts/Inter";
import type { CaptionWord } from "./types";
import { TEXT_COLOR } from "./types";

const { fontFamily } = loadFont();

interface Props {
  captions: CaptionWord[];
  accentColor: string;
}

interface TikTokPage {
  text: string;
  startMs: number;
  durationMs: number;
  tokens: Array<{ text: string; fromMs: number; toMs: number }>;
}

function mergeZeroDurationPages(pages: TikTokPage[]): TikTokPage[] {
  /** Merge zero-duration pages into adjacent pages (iterate backwards). */
  const result = [...pages];
  for (let i = result.length - 1; i >= 0; i--) {
    if (result[i].durationMs <= 0 && i > 0) {
      // Merge into previous page
      const prev = result[i - 1];
      result[i - 1] = {
        ...prev,
        text: prev.text + result[i].text,
        durationMs: prev.durationMs,
        tokens: [...prev.tokens, ...result[i].tokens],
      };
      result.splice(i, 1);
    }
  }
  return result;
}

export const Captions: React.FC<Props> = ({ captions, accentColor }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentTimeMs = (frame / fps) * 1000;

  if (!captions || captions.length === 0) return null;

  // Convert to @remotion/captions format
  const remotionCaptions = captions.map((c) => ({
    text: c.text,
    startMs: c.startMs,
    endMs: c.endMs,
    timestampMs: null as number | null,
    confidence: null as number | null,
  }));

  const { pages } = createTikTokStyleCaptions({
    captions: remotionCaptions,
    combineTokensWithinMilliseconds: 1300,
  });

  // Post-process: merge zero-duration pages
  const cleanPages = mergeZeroDurationPages(pages as TikTokPage[]);

  // Find current page
  const currentPage = cleanPages.find(
    (page) =>
      currentTimeMs >= page.startMs &&
      currentTimeMs < page.startMs + page.durationMs
  );

  if (!currentPage) return null;

  return (
    <AbsoluteFill
      style={{
        justifyContent: "flex-end",
        alignItems: "center",
        paddingBottom: 280,
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          fontFamily,
          fontSize: 52,
          fontWeight: 800,
          textAlign: "center",
          lineHeight: 1.3,
          maxWidth: 900,
          padding: "0 40px",
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          gap: 8,
          whiteSpace: "pre",
        }}
      >
        {currentPage.tokens.map((token, i) => {
          const isActive =
            currentTimeMs >= token.fromMs && currentTimeMs < token.toMs;
          const isPast = currentTimeMs >= token.toMs;

          // Spring-like pulse: scale up on entry, settle back
          const tokenAge = currentTimeMs - token.fromMs;
          const pulseScale = isActive
            ? interpolate(
                tokenAge,
                [0, 80, 200],
                [1.0, 1.12, 1.05],
                { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
              )
            : 1.0;

          // Glow effect on active word
          const glowSize = isActive ? 8 : 0;

          return (
            <span
              key={i}
              style={{
                color: isActive
                  ? accentColor
                  : isPast
                    ? TEXT_COLOR
                    : "rgba(255,255,255,0.35)",
                transform: `scale(${pulseScale})`,
                display: "inline-block",
                textShadow: isActive
                  ? `0 0 ${glowSize}px ${accentColor}90`
                  : "0 2px 4px rgba(0,0,0,0.8)",
              }}
            >
              {token.text}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
