import React from "react";
import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

export type TestShortProps = {
  titulo: string;
  guion: string;
};

export const TestShort: React.FC<TestShortProps> = ({ titulo, guion }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames, width, height } = useVideoConfig();

  const safeTitle = (titulo ?? "").trim() || "DEV AL GRANO";
  const safeScript = (guion ?? "").trim();

  const isVertical = height > width;

  // Entrada inmediata de toda la tarjeta con un rebote ligero
  const entrySpring = spring({
    frame,
    fps,
    config: { damping: 20, stiffness: 170, mass: 0.8 },
  });

  const progress = interpolate(
    frame,
    [0, Math.max(1, durationInFrames - 1)],
    [0, 100],
    {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    }
  );

  const glowPulse = interpolate(
    Math.sin((frame / Math.max(1, fps)) * Math.PI),
    [-1, 1],
    [0.85, 1.06]
  );

  const titleFontSize =
    safeTitle.length > 55
      ? isVertical
        ? 44
        : 42
      : safeTitle.length > 28
        ? isVertical
          ? 56
          : 52
        : isVertical
          ? 70
          : 64;

  const scriptFontSize =
    safeScript.length > 150
      ? isVertical
        ? 25
        : 23
      : safeScript.length > 75
        ? isVertical
          ? 31
          : 28
        : isVertical
          ? 37
          : 34;

  const cardScale = interpolate(entrySpring, [0, 1], [0.97, 1]);
  const cardY = interpolate(entrySpring, [0, 1], [10, 0]);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#050B16",
        backgroundImage:
          "linear-gradient(160deg, #071326 0%, #050B16 55%, #03070E 100%)",
        justifyContent: "center",
        alignItems: "center",
        padding: isVertical ? "76px 44px" : "60px 76px",
        fontFamily:
          "'Segoe UI', Inter, Roboto, Helvetica, Arial, sans-serif",
      }}
    >
      <div
        style={{
          position: "absolute",
          width: isVertical ? 680 : 860,
          height: isVertical ? 680 : 520,
          borderRadius: "50%",
          background:
            "radial-gradient(circle, rgba(34, 211, 238, 0.16) 0%, rgba(34, 211, 238, 0.03) 48%, transparent 72%)",
          transform: `scale(${glowPulse})`,
          pointerEvents: "none",
        }}
      />

      <div
        style={{
          position: "relative",
          overflow: "hidden",
          width: "100%",
          maxWidth: isVertical ? 920 : 1080,
          backgroundColor: "rgba(12, 16, 24, 0.94)",
          border: "1.5px solid rgba(34, 211, 238, 0.55)",
          borderRadius: 28,
          padding: isVertical ? "54px 42px 62px" : "48px 58px 56px",
          transform: `translateY(${cardY}px) scale(${cardScale})`,
          boxShadow:
            "0 30px 80px rgba(0, 0, 0, 0.7), 0 0 0 1px rgba(255, 255, 255, 0.04) inset",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 10,
            color: "#22D3EE",
            fontSize: isVertical ? 20 : 18,
            fontWeight: 700,
            letterSpacing: "0.16em",
            textTransform: "uppercase",
            marginBottom: 22,
          }}
        >
          <span
            style={{
              width: 9,
              height: 9,
              borderRadius: "50%",
              backgroundColor: "#22D3EE",
              boxShadow: "0 0 12px rgba(34, 211, 238, 0.85)",
              display: "inline-block",
            }}
          />
          <span>DEV AL GRANO</span>
        </div>

        <div style={{ textAlign: "center" }}>
          <h1
            style={{
              margin: 0,
              color: "#F8FAFC",
              fontSize: titleFontSize,
              fontWeight: 800,
              lineHeight: 1.14,
              letterSpacing: "-0.025em",
              wordBreak: "break-word",
            }}
          >
            {safeTitle}
          </h1>

          <div
            style={{
              height: 4,
              width: 120,
              margin: "22px auto 0",
              borderRadius: 999,
              background:
                "linear-gradient(90deg, rgba(34,211,238,0.2), #22D3EE, rgba(34,211,238,0.2))",
            }}
          />
        </div>

        {safeScript ? (
          <p
            style={{
              margin: "24px auto 0",
              maxWidth: "92%",
              textAlign: "center",
              color: "#CBD5E1",
              fontSize: scriptFontSize,
              fontWeight: 500,
              lineHeight: 1.42,
              wordBreak: "break-word",
            }}
          >
            {safeScript}
          </p>
        ) : null}

        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            bottom: 0,
            height: 6,
            backgroundColor: "rgba(34, 211, 238, 0.14)",
          }}
        >
          <div
            style={{
              height: "100%",
              width: `${progress}%`,
              backgroundColor: "#22D3EE",
            }}
          />
        </div>
      </div>
    </AbsoluteFill>
  );
};
