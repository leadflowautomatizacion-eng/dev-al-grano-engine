import React from "react";
import { useCurrentFrame } from "remotion";

export interface SubtitleCue {
  startFrame: number;
  endFrame: number;
  words: string[];
}

// No hay audio ni guion con tiempos para este Short en el proyecto: tiempos por defecto (30 fps).
const DEFAULT_CUES: SubtitleCue[] = [
  { startFrame: 0, endFrame: 52, words: ["Alibaba", "acaba", "de", "soltar"] },
  { startFrame: 52, endFrame: 105, words: ["Qwen4", "gratis", "en", "tu PC."] },
  { startFrame: 105, endFrame: 185, words: ["Un", "solo", "comando", "en terminal"] },
  { startFrame: 185, endFrame: 270, words: ["y genera", "código", "a toda", "velocidad."] },
  { startFrame: 270, endFrame: 360, words: ["Compite", "con modelos", "de", "20€ al mes"] },
  { startFrame: 360, endFrame: 450, words: ["pagando", "cero", "euros", "al mes."] },
];

export const KaraokeSubtitles: React.FC<{ cues?: SubtitleCue[] }> = ({ cues = DEFAULT_CUES }) => {
  const frame = useCurrentFrame();
  const activeCue = cues.find((c) => frame >= c.startFrame && frame < c.endFrame);
  if (!activeCue) return null;

  const progress =
    (frame - activeCue.startFrame) / Math.max(1, activeCue.endFrame - activeCue.startFrame);
  const activeWordIndex = Math.min(
    activeCue.words.length - 1,
    Math.floor(progress * activeCue.words.length)
  );

  return (
    <div
      style={{
        position: "absolute",
        top: 1300,
        // a la derecha deja libre la columna de botones de YouTube Shorts (≈12 % del ancho)
        left: 90,
        right: 150,
        display: "flex",
        justifyContent: "center",
        flexWrap: "wrap",
        gap: "12px 16px",
      }}
    >
      {activeCue.words.map((word, idx) => {
        const isCurrent = idx === activeWordIndex;
        return (
          <span
            key={`${word}-${idx}`}
            style={{
              fontFamily: "'Inter', sans-serif",
              fontSize: 52,
              fontWeight: 900,
              color: isCurrent ? "#090D16" : "#FFFFFF",
              background: isCurrent ? "#00FF88" : "rgba(9, 13, 22, 0.82)",
              padding: "6px 18px",
              borderRadius: 16,
              transform: isCurrent ? "scale(1.06)" : "scale(1)",
              textShadow: isCurrent ? "none" : "0 6px 22px rgba(0,0,0,0.95)",
              boxShadow: isCurrent ? "0 0 26px rgba(0, 255, 136, 0.55)" : "0 4px 14px rgba(0,0,0,0.5)",
            }}
          >
            {word}
          </span>
        );
      })}
    </div>
  );
};
