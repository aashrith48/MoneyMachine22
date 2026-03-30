/**
 * MAP_HIGHLIGHT scene — country/region zoom with pulse animation.
 * Uses react-simple-maps for SVG world maps inside Remotion.
 * Topology JSON should be pre-bundled as staticFile() in production.
 */
import React, { useEffect, useState } from "react";
import {
  AbsoluteFill,
  continueRender,
  delayRender,
  interpolate,
  useCurrentFrame,
} from "remotion";
import {
  ComposableMap,
  Geographies,
  Geography,
} from "react-simple-maps";
import { loadFont } from "@remotion/google-fonts/Inter";
import { BG_COLOR, TEXT_COLOR, type Scene } from "../types";

const { fontFamily } = loadFont();

// Use a CDN URL for development; in production, bundle as staticFile()
const TOPO_URL = "https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json";

interface Props {
  scene: Scene;
  accentColor: string;
}

export const MapHighlight: React.FC<Props> = ({ scene, accentColor }) => {
  const frame = useCurrentFrame();
  const [handle] = useState(() => delayRender("Loading map topology"));
  const [geoData, setGeoData] = useState<unknown>(null);

  useEffect(() => {
    fetch(TOPO_URL)
      .then((res) => res.json())
      .then((data) => {
        setGeoData(data);
        continueRender(handle);
      })
      .catch(() => {
        // MUST call continueRender on error or render hangs forever
        continueRender(handle);
      });
  }, [handle]);

  const mapScale = interpolate(frame, [0, 30], [150, 180], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const labelOpacity = interpolate(frame, [15, 30], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const pulseScale = 1 + 0.03 * Math.sin(frame * 0.15);

  if (!geoData) {
    return (
      <AbsoluteFill style={{ backgroundColor: BG_COLOR }} />
    );
  }

  return (
    <AbsoluteFill
      style={{
        backgroundColor: BG_COLOR,
        justifyContent: "center",
        alignItems: "center",
      }}
    >
      <div style={{ transform: `scale(${pulseScale})`, width: "100%", height: "70%" }}>
        <ComposableMap
          projection="geoMercator"
          projectionConfig={{ scale: mapScale, center: [0, 20] }}
          style={{ width: "100%", height: "100%" }}
        >
          <Geographies geography={geoData}>
            {({ geographies }: { geographies: any[] }) =>
              geographies.map((geo) => {
                const isHighlighted =
                  scene.mapRegion &&
                  geo.properties.name
                    ?.toLowerCase()
                    .includes(scene.mapRegion.toLowerCase());

                return (
                  <Geography
                    key={geo.rsmKey}
                    geography={geo}
                    fill={isHighlighted ? accentColor : "#1a1a2e"}
                    stroke="#333"
                    strokeWidth={0.5}
                    style={{
                      default: { outline: "none" },
                      hover: { outline: "none" },
                      pressed: { outline: "none" },
                    }}
                  />
                );
              })
            }
          </Geographies>
        </ComposableMap>
      </div>

      {/* Region label */}
      <div
        style={{
          position: "absolute",
          bottom: 200,
          fontFamily,
          fontSize: 48,
          fontWeight: 700,
          color: TEXT_COLOR,
          textAlign: "center",
          opacity: labelOpacity,
          textTransform: "uppercase",
          letterSpacing: 3,
        }}
      >
        {scene.mapRegion || scene.textOverlay}
      </div>

      {/* Script text */}
      <div
        style={{
          position: "absolute",
          bottom: 120,
          fontFamily,
          fontSize: 28,
          fontWeight: 400,
          color: TEXT_COLOR,
          textAlign: "center",
          opacity: labelOpacity,
          padding: "0 60px",
          maxWidth: 900,
        }}
      >
        {scene.scriptText}
      </div>
    </AbsoluteFill>
  );
};
