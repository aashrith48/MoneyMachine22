/**
 * Type definitions for the video rendering pipeline.
 * Data flows from Python (snake_case JSON) through a serialization
 * boundary that converts to camelCase before Remotion consumes it.
 */

export type SceneType =
  | "TITLE_CARD"
  | "MAP_HIGHLIGHT"
  | "DATA_CHART"
  | "TIMELINE"
  | "COMPARISON"
  | "QUOTE_CARD"
  | "KINETIC_TEXT"
  | "PHOTO_MONTAGE"
  | "ANIMATED_COUNTER";

export type TransitionType = "fade" | "slide" | "wipe" | "zoom" | "none";

export interface Scene {
  sceneNumber: number;
  type: SceneType;
  startSeconds: number;
  durationSeconds: number;
  scriptText: string;
  textOverlay: string;
  visualDescription: string;
  dataPoints?: Record<string, unknown> | null;
  stockSearchQuery?: string | null;
  mapRegion?: string | null;
  transitionType: TransitionType;
}

export interface CaptionWord {
  text: string;
  startMs: number;
  endMs: number;
}

export interface VideoInputProps {
  scenes: Scene[];
  captions: CaptionWord[];
  voiceoverPath: string;
  backgroundMusicPath?: string;
  accentColor: string;
}

// Accent color palette
export const ACCENT_COLORS = {
  blue: "#3B82F6",
  crimson: "#DC2626",
  gold: "#F59E0B",
} as const;

export const BG_COLOR = "#0A0A0A";
export const TEXT_COLOR = "#FFFFFF";
export const FPS = 30;
export const WIDTH = 1080;
export const HEIGHT = 1920;
