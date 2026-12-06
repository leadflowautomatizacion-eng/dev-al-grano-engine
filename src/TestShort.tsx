import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export type TestShortProps = {
  titulo: string;
  guion: string;
};

export const TestShort: React.FC<TestShortProps> = ({ titulo, guion }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const scale = spring({ frame, fps, config: { damping: 16, stiffness: 140 } });
  const opacity = interpolate(frame, [0, 15], [0, 1], { extrapolateRight: "clamp" });

  const textoTitulo = titulo || "TestShort";

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#060E1D",
        justifyContent: "center",
        alignItems: "center",
        padding: 72,
      }}
    >
      <div
        style={{
          backgroundColor: "#111111",
          border: "2px solid #22D3EE",
          borderRadius: 28,
          padding: "56px 48px",
          opacity,
          transform: `scale(${scale})`,
          textAlign: "center",
          boxShadow: "0 20px 50px rgba(0,0,0,0.6)",
          maxWidth: 940,
        }}
      >
        <div
          style={{
            color: "#22D3EE",
            fontSize: 28,
            fontWeight: 700,
            letterSpacing: 2,
            marginBottom: 20,
            fontFamily: "sans-serif",
          }}
        >
          DEV AL GRANO · TEST NUBE
        </div>

        <div
          style={{
            color: "#F8FAFC",
            fontSize: 64,
            fontWeight: 800,
            lineHeight: 1.15,
            fontFamily: "sans-serif",
          }}
        >
          {textoTitulo}
        </div>

        {guion ? (
          <div
            style={{
              color: "#CBD5E1",
              fontSize: 32,
              fontWeight: 500,
              lineHeight: 1.35,
              marginTop: 28,
              fontFamily: "sans-serif",
            }}
          >
            {guion}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};
