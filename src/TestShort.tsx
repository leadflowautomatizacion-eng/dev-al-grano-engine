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
  const safeFps = Math.max(1, fps);
  const safeDuration = Math.max(1, durationInFrames - 1);
  const timeSec = frame / safeFps;

  // Entrada rápida desde el fotograma 0
  const enterSpring = spring({
    frame,
    fps: safeFps,
    config: { damping: 14, stiffness: 175, mass: 0.78 },
  });

  const clipProgress = interpolate(frame, [0, safeDuration], [0, 100], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Fondo y contexto en movimiento continuo
  const gridX = (frame * 1.05) % 64;
  const gridY = (frame * 0.6) % 64;
  const auraX = Math.sin(timeSec * 0.8) * (isVertical ? 120 : 210);
  const auraY = Math.cos(timeSec * 0.65) * (isVertical ? 140 : 95);

  // Animación del personaje (cabeza, parpadeo y brazos)
  const headBobY = Math.sin(timeSec * 3.8) * 5;
  const headTiltDeg = Math.sin(timeSec * 2.2) * 3.2;
  const leftArmAngle = Math.sin(timeSec * 3.2) * 14 - 8;
  const rightArmAngle = -Math.sin(timeSec * 3.2 + 0.7) * 16 + 10;

  const blinkCycle = timeSec % 3.4;
  const isBlinking = blinkCycle > 3.24;
  const eyeScaleY = isBlinking ? 0.12 : 1;

  // Métricas dinámicas sincronizadas con el avance del clip
  const metric1Value = Math.min(
    99,
    Math.round(62 + (clipProgress / 100) * 34 + Math.sin(timeSec * 4) * 2)
  );
  const metric2Value = Math.min(
    100,
    Math.round(45 + (clipProgress / 100) * 48 + Math.cos(timeSec * 3.5) * 3)
  );
  const metric3Speed = (1.2 + (clipProgress / 100) * 2.4).toFixed(1);

  const titleFontSize =
    safeTitle.length > 52
      ? isVertical
        ? 42
        : 40
      : safeTitle.length > 28
        ? isVertical
          ? 52
          : 48
        : isVertical
          ? 62
          : 58;

  const scriptFontSize =
    safeScript.length > 140
      ? isVertical
        ? 24
        : 22
      : safeScript.length > 70
        ? isVertical
          ? 29
          : 26
        : isVertical
          ? 34
          : 30;

  const stageScale = interpolate(enterSpring, [0, 1], [0.95, 1]);
  const stageY = interpolate(enterSpring, [0, 1], [16, 0]);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#040812",
        overflow: "hidden",
        justifyContent: "center",
        alignItems: "center",
        padding: isVertical ? "56px 32px" : "40px 56px",
        fontFamily: "'Segoe UI', Inter, Roboto, Helvetica, Arial, sans-serif",
      }}
    >
      {/* Rejilla de contexto */}
      <div
        style={{
          position: "absolute",
          inset: -120,
          backgroundImage: `
            linear-gradient(to right, rgba(34, 211, 238, 0.08) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(34, 211, 238, 0.08) 1px, transparent 1px)
          `,
          backgroundSize: "64px 64px",
          transform: `translate(${gridX}px, ${gridY}px)`,
        }}
      />

      {/* Luz ambiental */}
      <div
        style={{
          position: "absolute",
          width: isVertical ? 640 : 820,
          height: isVertical ? 640 : 540,
          borderRadius: "50%",
          background:
            "radial-gradient(circle, rgba(34, 211, 238, 0.24) 0%, rgba(99, 102, 241, 0.12) 45%, transparent 72%)",
          transform: `translate(${auraX}px, ${auraY}px)`,
          pointerEvents: "none",
        }}
      />

      {/* Escenario principal */}
      <div
        style={{
          position: "relative",
          width: "100%",
          maxWidth: isVertical ? 980 : 1200,
          borderRadius: 28,
          padding: isVertical ? "38px 32px 34px" : "34px 44px 30px",
          background:
            "linear-gradient(150deg, rgba(12, 18, 32, 0.94) 0%, rgba(7, 11, 20, 0.97) 100%)",
          border: "2px solid rgba(34, 211, 238, 0.6)",
          boxShadow:
            "0 30px 90px rgba(0, 0, 0, 0.8), 0 0 42px rgba(34, 211, 238, 0.14)",
          transform: `translateY(${stageY}px) scale(${stageScale})`,
          overflow: "hidden",
        }}
      >
        {/* Barra superior de contexto y estado */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 12,
            marginBottom: 24,
            flexWrap: "wrap",
          }}
        >
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 10,
              padding: "7px 14px",
              borderRadius: 999,
              backgroundColor: "rgba(34, 211, 238, 0.14)",
              border: "1px solid rgba(34, 211, 238, 0.45)",
              color: "#22D3EE",
              fontSize: 15,
              fontWeight: 800,
              letterSpacing: "0.14em",
              textTransform: "uppercase",
            }}
          >
            <span
              style={{
                width: 9,
                height: 9,
                borderRadius: "50%",
                backgroundColor: "#22D3EE",
                boxShadow: "0 0 12px #22D3EE",
              }}
            />
            <span>DEV AL GRANO · CONTEXTO ACTIVO</span>
          </div>

          <div
            style={{
              color: "#94A3B8",
              fontSize: 15,
              fontWeight: 700,
              letterSpacing: "0.1em",
              textTransform: "uppercase",
            }}
          >
            AVANCE {Math.round(clipProgress)}%
          </div>
        </div>

        {/* Zona central: Personaje animado + Contenido principal */}
        <div
          style={{
            display: "flex",
            flexDirection: isVertical ? "column" : "row",
            alignItems: "center",
            gap: isVertical ? 24 : 36,
            marginBottom: 26,
          }}
        >
          {/* Personaje animado */}
          <div
            style={{
              flexShrink: 0,
              width: isVertical ? 210 : 230,
              height: isVertical ? 210 : 230,
              borderRadius: 24,
              backgroundColor: "rgba(15, 23, 42, 0.85)",
              border: "1px solid rgba(129, 140, 248, 0.35)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              boxShadow: "inset 0 0 28px rgba(34, 211, 238, 0.12)",
            }}
          >
            <svg
              width={isVertical ? 185 : 205}
              height={isVertical ? 185 : 205}
              viewBox="0 0 220 220"
            >
              {/* Torso */}
              <path
                d="M52 198 C56 154, 82 134, 110 134 C138 134, 164 154, 168 198 Z"
                fill="#1E293B"
                stroke="#22D3EE"
                strokeWidth="3"
              />
              {/* Franja de chaqueta */}
              <path
                d="M92 137 L110 176 L128 137"
                fill="none"
                stroke="#818CF8"
                strokeWidth="4"
                strokeLinecap="round"
                strokeLinejoin="round"
              />

              {/* Brazo izquierdo */}
              <g
                style={{
                  transformOrigin: "64px 152px",
                  transform: `rotate(${leftArmAngle}deg)`,
                }}
              >
                <rect
                  x="34"
                  y="144"
                  width="34"
                  height="16"
                  rx="8"
                  fill="#334155"
                  stroke="#22D3EE"
                  strokeWidth="2.5"
                />
                <circle cx="34" cy="152" r="8" fill="#22D3EE" />
              </g>

              {/* Brazo derecho */}
              <g
                style={{
                  transformOrigin: "156px 152px",
                  transform: `rotate(${rightArmAngle}deg)`,
                }}
              >
                <rect
                  x="152"
                  y="144"
                  width="34"
                  height="16"
                  rx="8"
                  fill="#334155"
                  stroke="#818CF8"
                  strokeWidth="2.5"
                />
                <circle cx="186" cy="152" r="8" fill="#818CF8" />
              </g>

              {/* Cabeza animada */}
              <g
                style={{
                  transformOrigin: "110px 92px",
                  transform: `translateY(${headBobY}px) rotate(${headTiltDeg}deg)`,
                }}
              >
                <rect
                  x="64"
                  y="42"
                  width="92"
                  height="88"
                  rx="28"
                  fill="#0F172A"
                  stroke="#22D3EE"
                  strokeWidth="3.5"
                />
                {/* Visor / detalle superior */}
                <rect
                  x="82"
                  y="54"
                  width="56"
                  height="8"
                  rx="4"
                  fill="#22D3EE"
                  opacity="0.75"
                />
                {/* Ojos con parpadeo */}
                <g
                  style={{
                    transformOrigin: "88px 86px",
                    transform: `scaleY(${eyeScaleY})`,
                  }}
                >
                  <circle cx="88" cy="86" r="8" fill="#FFFFFF" />
                  <circle cx="90" cy="86" r="4" fill="#0284C7" />
                </g>
                <g
                  style={{
                    transformOrigin: "132px 86px",
                    transform: `scaleY(${eyeScaleY})`,
                  }}
                >
                  <circle cx="132" cy="86" r="8" fill="#FFFFFF" />
                  <circle cx="134" cy="86" r="4" fill="#0284C7" />
                </g>
                {/* Boca / indicador activo */}
                <path
                  d="M90 108 Q110 118 130 108"
                  fill="none"
                  stroke="#22D3EE"
                  strokeWidth="3.5"
                  strokeLinecap="round"
                />
              </g>
            </svg>
          </div>

          {/* Título y guion */}
          <div
            style={{
              flex: 1,
              textAlign: isVertical ? "center" : "left",
              minWidth: 0,
            }}
          >
            <h1
              style={{
                margin: 0,
                color: "#FFFFFF",
                fontSize: titleFontSize,
                fontWeight: 900,
                lineHeight: 1.12,
                letterSpacing: "-0.025em",
                textShadow: "0 6px 24px rgba(34, 211, 238, 0.22)",
                wordBreak: "break-word",
              }}
            >
              {safeTitle}
            </h1>

            {safeScript ? (
              <p
                style={{
                  margin: "16px 0 0",
                  color: "#E2E8F0",
                  fontSize: scriptFontSize,
                  fontWeight: 500,
                  lineHeight: 1.4,
                  wordBreak: "break-word",
                }}
              >
                {safeScript}
              </p>
            ) : null}
          </div>
        </div>

        {/* Panel de métricas animadas */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: isVertical ? "1fr" : "repeat(3, 1fr)",
            gap: 16,
          }}
        >
          {/* Métrica 1 */}
          <div
            style={{
              padding: "16px 18px",
              borderRadius: 18,
              backgroundColor: "rgba(255, 255, 255, 0.03)",
              border: "1px solid rgba(34, 211, 238, 0.25)",
            }}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "baseline",
                marginBottom: 10,
              }}
            >
              <span
                style={{
                  color: "#94A3B8",
                  fontSize: 13,
                  fontWeight: 700,
                  letterSpacing: "0.1em",
                  textTransform: "uppercase",
                }}
              >
                IMPACTO VISUAL
              </span>
              <span
                style={{
                  color: "#22D3EE",
                  fontSize: 24,
                  fontWeight: 800,
                }}
              >
                {metric1Value}%
              </span>
            </div>
            <div
              style={{
                height: 7,
                borderRadius: 999,
                backgroundColor: "rgba(255, 255, 255, 0.08)",
                overflow: "hidden",
              }}
            >
              <div
                style={{
                  height: "100%",
                  width: `${metric1Value}%`,
                  backgroundColor: "#22D3EE",
                }}
              />
            </div>
          </div>

          {/* Métrica 2 */}
          <div
            style={{
              padding: "16px 18px",
              borderRadius: 18,
              backgroundColor: "rgba(255, 255, 255, 0.03)",
              border: "1px solid rgba(129, 140, 248, 0.3)",
            }}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "baseline",
                marginBottom: 10,
              }}
            >
              <span
                style={{
                  color: "#94A3B8",
                  fontSize: 13,
                  fontWeight: 700,
                  letterSpacing: "0.1em",
                  textTransform: "uppercase",
                }}
              >
                RITMO DE ESCENA
              </span>
              <span
                style={{
                  color: "#A5B4FC",
                  fontSize: 24,
                  fontWeight: 800,
                }}
              >
                {metric2Value}%
              </span>
            </div>
            <div
              style={{
                height: 7,
                borderRadius: 999,
                backgroundColor: "rgba(255, 255, 255, 0.08)",
                overflow: "hidden",
              }}
            >
              <div
                style={{
                  height: "100%",
                  width: `${metric2Value}%`,
                  backgroundColor: "#818CF8",
                }}
              />
            </div>
          </div>

          {/* Métrica 3 */}
          <div
            style={{
              padding: "16px 18px",
              borderRadius: 18,
              backgroundColor: "rgba(255, 255, 255, 0.03)",
              border: "1px solid rgba(56, 189, 248, 0.25)",
            }}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "baseline",
                marginBottom: 10,
              }}
            >
              <span
                style={{
                  color: "#94A3B8",
                  fontSize: 13,
                  fontWeight: 700,
                  letterSpacing: "0.1em",
                  textTransform: "uppercase",
                }}
              >
                CADENCIA DINÁMICA
              </span>
              <span
                style={{
                  color: "#38BDF8",
                  fontSize: 24,
                  fontWeight: 800,
                }}
              >
                {metric3Speed}x
              </span>
            </div>
            <div
              style={{
                height: 7,
                borderRadius: 999,
                backgroundColor: "rgba(255, 255, 255, 0.08)",
                overflow: "hidden",
              }}
            >
              <div
                style={{
                  height: "100%",
                  width: `${Math.min(100, Math.round((Number(metric3Speed) / 3.6) * 100))}%`,
                  background: "linear-gradient(90deg, #22D3EE, #818CF8)",
                }}
              />
            </div>
          </div>
        </div>

        {/* Barra de progreso inferior */}
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            bottom: 0,
            height: 6,
            backgroundColor: "rgba(255, 255, 255, 0.08)",
          }}
        >
          <div
            style={{
              height: "100%",
              width: `${clipProgress}%`,
              background: "linear-gradient(90deg, #22D3EE 0%, #818CF8 100%)",
            }}
          />
        </div>
      </div>
    </AbsoluteFill>
  );
};
