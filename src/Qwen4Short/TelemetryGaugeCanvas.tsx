import React, { useEffect, useRef } from "react";

interface GaugeProps {
  progress: number;
  valueText: string;
  label: string;
  accentColor: string;
}

export const TelemetryGaugeCanvas: React.FC<GaugeProps> = ({
  progress,
  valueText,
  label,
  accentColor,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const size = 210;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.clearRect(0, 0, size, size);
    const cx = size / 2;
    const cy = size / 2 + 12;
    const r = 74;
    const startAngle = Math.PI * 0.8;
    const endAngle = Math.PI * 2.2;

    ctx.beginPath();
    ctx.arc(cx, cy, r, startAngle, endAngle);
    ctx.strokeStyle = "rgba(255, 255, 255, 0.1)";
    ctx.lineWidth = 14;
    ctx.lineCap = "round";
    ctx.stroke();

    const clamped = Math.max(0, Math.min(1, progress));
    const currentAngle = startAngle + (endAngle - startAngle) * clamped;

    ctx.save();
    ctx.beginPath();
    ctx.arc(cx, cy, r, startAngle, currentAngle);
    ctx.strokeStyle = accentColor;
    ctx.shadowColor = accentColor;
    ctx.shadowBlur = 18;
    ctx.lineWidth = 14;
    ctx.lineCap = "round";
    ctx.stroke();
    ctx.restore();
  }, [progress, accentColor]);

  return (
    <div
      style={{
        flex: 1,
        background: "#111827",
        border: "1px solid rgba(255,255,255,0.12)",
        borderRadius: 24,
        padding: "18px 16px",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
      }}
    >
      <div style={{ position: "relative", width: size, height: 186 }}>
        <canvas ref={canvasRef} width={size} height={size} />
        <div
          style={{
            position: "absolute",
            inset: 0,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            paddingTop: 22,
          }}
        >
          <span
            style={{
              fontFamily: "'JetBrains Mono', monospace",
              fontSize: 27,
              fontWeight: 800,
              color: "#FFFFFF",
              whiteSpace: "nowrap",
            }}
          >
            {valueText}
          </span>
        </div>
      </div>
      <span
        style={{
          fontFamily: "'Inter', sans-serif",
          fontSize: 22,
          fontWeight: 700,
          color: "#94A3B8",
          letterSpacing: 0.6,
          textTransform: "uppercase",
        }}
      >
        {label}
      </span>
    </div>
  );
};
