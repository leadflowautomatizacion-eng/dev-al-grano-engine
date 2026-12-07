import React, { useEffect, useRef } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";

export const AnimatedGridCanvas: React.FC = () => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.fillStyle = "#090D16";
    ctx.fillRect(0, 0, width, height);

    const pulse = 0.5 + 0.5 * Math.sin(frame * 0.06);
    const radius = 520 + pulse * 90;
    const grad = ctx.createRadialGradient(
      width / 2,
      height * 0.44,
      40,
      width / 2,
      height * 0.44,
      radius
    );
    grad.addColorStop(0, "rgba(0, 255, 136, 0.13)");
    grad.addColorStop(0.55, "rgba(0, 212, 255, 0.06)");
    grad.addColorStop(1, "rgba(9, 13, 22, 0)");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, width, height);

    const spacing = 48;
    for (let x = spacing; x < width; x += spacing) {
      for (let y = spacing; y < height; y += spacing) {
        const wave = Math.sin((x + y) * 0.006 - frame * 0.08);
        const alpha = 0.08 + Math.max(0, wave) * 0.14;
        ctx.fillStyle = `rgba(148, 163, 184, ${alpha.toFixed(3)})`;
        ctx.beginPath();
        ctx.arc(x, y, 1.8, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    const scanY = ((frame * 7) % (height + 200)) - 100;
    const scanGrad = ctx.createLinearGradient(0, scanY - 60, 0, scanY + 60);
    scanGrad.addColorStop(0, "rgba(0, 212, 255, 0)");
    scanGrad.addColorStop(0.5, "rgba(0, 212, 255, 0.07)");
    scanGrad.addColorStop(1, "rgba(0, 212, 255, 0)");
    ctx.fillStyle = scanGrad;
    ctx.fillRect(0, scanY - 60, width, 120);
  }, [frame, width, height]);

  return (
    <canvas
      ref={canvasRef}
      width={width}
      height={height}
      style={{ position: "absolute", inset: 0 }}
    />
  );
};
