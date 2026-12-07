import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { TelemetryGaugeCanvas } from "./TelemetryGaugeCanvas";

const CheckIcon: React.FC<{ color?: string }> = ({ color = "#00FF88" }) => (
  <svg width="26" height="26" viewBox="0 0 24 24" fill="none">
    <circle cx="12" cy="12" r="10" fill={color} fillOpacity="0.18" />
    <path
      d="M8 12.5L10.8 15.3L16.5 9.5"
      stroke={color}
      strokeWidth="2.6"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </svg>
);

// Prompt de terminal en SVG (sin depender del glifo «❯» de la fuente)
const PromptIcon: React.FC = () => (
  <svg width="20" height="20" viewBox="0 0 20 20" fill="none" style={{ marginRight: 10, verticalAlign: "-2px" }}>
    <path d="M6 4L13 10L6 16" stroke="#00FF88" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

export const ScenePriceClash: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const cardIn = spring({ fps, frame, config: { damping: 14, stiffness: 170 } });
  const strikeWidth = interpolate(frame, [10, 26], [0, 100], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const localPop = spring({
    fps,
    frame: Math.max(0, frame - 10),
    config: { damping: 12, stiffness: 180 },
  });

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 24, width: "100%" }}>
      <div
        style={{
          background: "rgba(17, 24, 39, 0.9)",
          border: "1px solid rgba(255, 59, 92, 0.35)",
          borderRadius: 28,
          padding: "28px 34px",
          transform: `scale(${0.94 + 0.06 * cardIn})`,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        <div>
          <div style={{ color: "#94A3B8", fontSize: 22, fontWeight: 700 }}>IA EN LA NUBE</div>
          <div style={{ color: "#E2E8F0", fontSize: 32, fontWeight: 800, marginTop: 6 }}>
            Suscripción mensual
          </div>
        </div>
        <div style={{ position: "relative" }}>
          <span
            style={{
              fontFamily: "'JetBrains Mono', monospace",
              fontSize: 50,
              fontWeight: 800,
              color: "#FF3B5C",
            }}
          >
            20€/mes
          </span>
          <div
            style={{
              position: "absolute",
              top: "52%",
              left: -4,
              width: `${strikeWidth}%`,
              height: 7,
              background: "#FF3B5C",
              borderRadius: 4,
              transform: "rotate(-8deg)",
              boxShadow: "0 0 14px rgba(255,59,92,0.8)",
            }}
          />
        </div>
      </div>

      <div style={{ display: "flex", justifyContent: "center", margin: "-8px 0" }}>
        <div
          style={{
            background: "#1E293B",
            border: "2px solid rgba(255,255,255,0.18)",
            borderRadius: 999,
            padding: "8px 26px",
            color: "#FFFFFF",
            fontSize: 23,
            fontWeight: 900,
            letterSpacing: 2,
          }}
        >
          VS
        </div>
      </div>

      <div
        style={{
          background: "linear-gradient(145deg, #0F1F1C 0%, #111827 100%)",
          border: "2px solid #00FF88",
          boxShadow: "0 0 42px rgba(0, 255, 136, 0.22)",
          borderRadius: 30,
          padding: "34px",
          transform: `scale(${0.92 + 0.08 * localPop})`,
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div>
            <span
              style={{
                background: "rgba(0, 255, 136, 0.16)",
                color: "#00FF88",
                padding: "6px 16px",
                borderRadius: 999,
                fontSize: 20,
                fontWeight: 800,
              }}
            >
              OPEN WEIGHTS • LOCAL
            </span>
            <div style={{ color: "#FFFFFF", fontSize: 42, fontWeight: 900, marginTop: 14 }}>
              Qwen 4 en tu PC
            </div>
          </div>
          <div
            style={{
              fontFamily: "'JetBrains Mono', monospace",
              fontSize: 64,
              fontWeight: 900,
              color: "#00FF88",
              textShadow: "0 0 24px rgba(0,255,136,0.5)",
            }}
          >
            0€
          </div>
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", gap: 18, marginTop: 24 }}>
          {["Sin cuota", "100% Privado", "Offline"].map((item) => (
            <div
              key={item}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 8,
                color: "#E2E8F0",
                fontSize: 22,
                fontWeight: 700,
              }}
            >
              <CheckIcon />
              <span>{item}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export const SceneTerminalLive: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({ fps, frame, config: { damping: 15, stiffness: 160 } });
  const cmd = "ollama run qwen4";
  const typedChars = Math.floor(
    interpolate(frame, [0, 24], [0, cmd.length], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    })
  );

  const codeLines = [
    { text: ">>> Cargando Qwen4 (Q4_K_M) en GPU...", color: "#94A3B8", showAt: 26 },
    { text: "export async function analizarRepo(url: string) {", color: "#00D4FF", showAt: 40 },
    { text: "  const res = await fetch(url);", color: "#E2E8F0", showAt: 52 },
    { text: "  return await res.json(); // 0€ coste API", color: "#00FF88", showAt: 64 },
    { text: "}", color: "#00D4FF", showAt: 74 },
  ];

  const tokPerSec = Math.round(
    interpolate(frame, [28, 75], [0, 68], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    })
  );
  const vramGb = interpolate(frame, [20, 55], [0, 5.8], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        gap: 22,
        width: "100%",
        transform: `translateY(${(1 - enter) * 30}px)`,
        opacity: enter,
      }}
    >
      <div
        style={{
          background: "#0B0F19",
          border: "1px solid rgba(255,255,255,0.15)",
          borderRadius: 26,
          overflow: "hidden",
          boxShadow: "0 20px 50px rgba(0,0,0,0.6)",
        }}
      >
        <div
          style={{
            background: "#161E2E",
            padding: "16px 24px",
            display: "flex",
            alignItems: "center",
            gap: 10,
          }}
        >
          <span style={{ width: 14, height: 14, borderRadius: 7, background: "#FF5F56" }} />
          <span style={{ width: 14, height: 14, borderRadius: 7, background: "#FFBD2E" }} />
          <span style={{ width: 14, height: 14, borderRadius: 7, background: "#27C93F" }} />
          <span
            style={{
              marginLeft: 14,
              fontFamily: "'JetBrains Mono', monospace",
              fontSize: 20,
              color: "#94A3B8",
            }}
          >
            zsh — local-ai
          </span>
        </div>

        <div
          style={{
            padding: "26px 28px",
            fontFamily: "'JetBrains Mono', monospace",
            fontSize: 23,
            lineHeight: 1.55,
            minHeight: 270,
          }}
        >
          <div style={{ color: "#FFFFFF", fontWeight: 700 }}>
            <PromptIcon />
            {cmd.slice(0, typedChars)}
            {frame % 16 < 8 && (
              <span
                style={{
                  display: "inline-block",
                  width: 12,
                  height: 24,
                  background: "#00FF88",
                  marginLeft: 4,
                  verticalAlign: "middle",
                }}
              />
            )}
          </div>

          <div style={{ marginTop: 16 }}>
            {codeLines.map(
              (line, idx) =>
                frame >= line.showAt && (
                  <div key={idx} style={{ color: line.color, fontWeight: 600, whiteSpace: "pre" }}>
                    {line.text}
                  </div>
                )
            )}
          </div>
        </div>
      </div>

      <div style={{ display: "flex", gap: 20 }}>
        <TelemetryGaugeCanvas
          progress={tokPerSec / 85}
          valueText={`${tokPerSec} t/s`}
          label="Velocidad Local"
          accentColor="#00FF88"
        />
        <TelemetryGaugeCanvas
          progress={vramGb / 8}
          valueText={`${vramGb.toFixed(1)} GB`}
          label="Consumo VRAM"
          accentColor="#00D4FF"
        />
      </div>
    </div>
  );
};

export const SceneBenchmarksBento: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const bars = [
    { name: "Qwen 4 (Local • 0€)", score: 92, highlight: true },
    { name: "Modelo Cloud A (20€/mes)", score: 90, highlight: false },
    { name: "Modelo Cloud B (22€/mes)", score: 86, highlight: false },
  ];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 22, width: "100%" }}>
      <div
        style={{
          background: "#111827",
          border: "1px solid rgba(255,255,255,0.14)",
          borderRadius: 28,
          padding: "32px 34px",
        }}
      >
        <div
          style={{
            color: "#00D4FF",
            fontSize: 21,
            fontWeight: 800,
            letterSpacing: 1.2,
            textTransform: "uppercase",
          }}
        >
          RENDIMIENTO EN CÓDIGO Y LÓGICA
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 24, marginTop: 24 }}>
          {bars.map((bar, i) => {
            const grow = spring({
              fps,
              frame: Math.max(0, frame - i * 8),
              config: { damping: 14, stiffness: 140 },
            });
            const pct = Math.round(bar.score * grow);

            return (
              <div key={bar.name}>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    marginBottom: 10,
                    fontSize: 24,
                    fontWeight: 800,
                    color: bar.highlight ? "#FFFFFF" : "#94A3B8",
                  }}
                >
                  <span>{bar.name}</span>
                  <span
                    style={{
                      fontFamily: "'JetBrains Mono', monospace",
                      color: bar.highlight ? "#00FF88" : "#CBD5E1",
                    }}
                  >
                    {pct}%
                  </span>
                </div>
                <div
                  style={{
                    width: "100%",
                    height: 22,
                    background: "rgba(255,255,255,0.08)",
                    borderRadius: 999,
                    overflow: "hidden",
                  }}
                >
                  <div
                    style={{
                      width: `${bar.score * grow}%`,
                      height: "100%",
                      borderRadius: 999,
                      background: bar.highlight
                        ? "linear-gradient(90deg, #00D4FF 0%, #00FF88 100%)"
                        : "#334155",
                      boxShadow: bar.highlight ? "0 0 20px rgba(0, 255, 136, 0.5)" : "none",
                    }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <div style={{ display: "flex", gap: 18 }}>
        {[
          { k: "1 Comando", v: "Instalación" },
          { k: "8 GB RAM", v: "Recomendado" },
          { k: "0€/mes", v: "Coste fijo" },
        ].map((box) => (
          <div
            key={box.v}
            style={{
              flex: 1,
              background: "#111827",
              border: "1px solid rgba(0, 255, 136, 0.28)",
              borderRadius: 22,
              padding: "20px 14px",
              textAlign: "center",
            }}
          >
            <div
              style={{
                fontFamily: "'JetBrains Mono', monospace",
                fontSize: 28,
                fontWeight: 900,
                color: "#00FF88",
              }}
            >
              {box.k}
            </div>
            <div style={{ fontSize: 19, fontWeight: 700, color: "#94A3B8", marginTop: 6 }}>{box.v}</div>
          </div>
        ))}
      </div>
    </div>
  );
};
