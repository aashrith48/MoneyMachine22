/**
 * SceneRouter — maps scene type strings from scenes.json to template components.
 */
import React from "react";
import { TitleCard } from "./scenes/TitleCard";
import { MapHighlight } from "./scenes/MapHighlight";
import { DataChart } from "./scenes/DataChart";
import { Timeline } from "./scenes/Timeline";
import { Comparison } from "./scenes/Comparison";
import { QuoteCard } from "./scenes/QuoteCard";
import { KineticText } from "./scenes/KineticText";
import { PhotoMontage } from "./scenes/PhotoMontage";
import { AnimatedCounter } from "./scenes/AnimatedCounter";
import type { Scene, SceneType } from "./types";

interface Props {
  scene: Scene;
  accentColor: string;
}

const SCENE_MAP: Record<SceneType, React.FC<Props>> = {
  TITLE_CARD: TitleCard,
  MAP_HIGHLIGHT: MapHighlight,
  DATA_CHART: DataChart,
  TIMELINE: Timeline,
  COMPARISON: Comparison,
  QUOTE_CARD: QuoteCard,
  KINETIC_TEXT: KineticText,
  PHOTO_MONTAGE: PhotoMontage,
  ANIMATED_COUNTER: AnimatedCounter,
};

export const SceneRouter: React.FC<Props> = ({ scene, accentColor }) => {
  const Component = SCENE_MAP[scene.type] || KineticText;
  return <Component scene={scene} accentColor={accentColor} />;
};
