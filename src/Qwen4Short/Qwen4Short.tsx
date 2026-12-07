import React from "react";
import { AbsoluteFill, Sequence, useCurrentFrame, useVideoConfig } from "remotion";
import { AnimatedGridCanvas } from "./AnimatedGridCanvas";
import { SceneBenchmarksBento, ScenePriceClash, SceneTerminalLive } from "./Scenes";
import { KaraokeSubtitles } from "./KaraokeSubtitles";
import { cargarFuentes } from "./fonts";

cargarFuentes();

export const Qwen4Short: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const progressPct = (frame / durationInFrames) * 100;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#090D16",
        fontFamily: "'Inter', system-ui, sans-serif",
      }}
    >
      <AnimatedGridCanvas />

      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          height: 8,
          width: `${progressPct}%`,
          background: "linear-gradient(90deg, #00D4FF, #00FF88)",
          boxShadow: "0 0 16px #00FF88",
        }}
      />

      <div
        style={{
          position: "absolute",
          top: 125,
          left: 72,
          right: 72,
          display: "flex",
          flexDirection: "column",
          alignItems: "flex-start",
        }}
      >
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 12,
            background: "rgba(17, 24, 39, 0.9)",
            border: "1px solid rgba(0, 212, 255, 0.4)",
            borderRadius: 999,
            padding: "10px 22px",
            marginBottom: 18,
          }}
        >
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
            <rect width="24" height="24" rx="6" fill="#00D4FF" fillOpacity="0.2" />
            <path
              d="M7 9L11 12L7 15M13 15H17"
              stroke="#00D4FF"
              strokeWidth="2.4"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          <span style={{ color: "#E2E8F0", fontSize: 22, fontWeight: 800, letterSpacing: 1.5 }}>
            DEV AL GRANO
          </span>
        </div>

        <div
          style={{
            color: "#FFFFFF",
            fontSize: 68,
            fontWeight: 900,
            lineHeight: 1.05,
            letterSpacing: -1.5,
          }}
        >
          QWEN 4 EN TU PC
        </div>
        <div
          style={{
            color: "#00FF88",
            fontSize: 82,
            fontWeight: 900,
            lineHeight: 1.05,
            letterSpacing: -2,
            textShadow: "0 0 34px rgba(0, 255, 136, 0.45)",
          }}
        >
          0€ AL MES
        </div>
      </div>

      <div style={{ position: "absolute", top: 445, left: 72, right: 72 }}>
        <Sequence from={0} durationInFrames={105} layout="none">
          <ScenePriceClash />
        </Sequence>
        <Sequence from={105} durationInFrames={165} layout="none">
          <SceneTerminalLive />
        </Sequence>
        <Sequence from={270} durationInFrames={180} layout="none">
          <SceneBenchmarksBento />
        </Sequence>
      </div>

      <KaraokeSubtitles />
    </AbsoluteFill>
  );
};
