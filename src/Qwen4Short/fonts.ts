import { continueRender, delayRender, staticFile } from "remotion";

// Inter y JetBrains Mono (licencia OFL) incluidas en public/fonts: render determinista y sin red.
const FUENTES: { family: string; file: string; weight: string }[] = [
  { family: "Inter", file: "Inter-SemiBold.otf", weight: "600" },
  { family: "Inter", file: "Inter-Bold.otf", weight: "700" },
  { family: "Inter", file: "Inter-ExtraBold.otf", weight: "800" },
  { family: "Inter", file: "Inter-Black.otf", weight: "900" },
  { family: "JetBrains Mono", file: "JetBrainsMono-SemiBold.ttf", weight: "600" },
  { family: "JetBrains Mono", file: "JetBrainsMono-Bold.ttf", weight: "700" },
  { family: "JetBrains Mono", file: "JetBrainsMono-ExtraBold.ttf", weight: "800" },
  { family: "JetBrains Mono", file: "JetBrainsMono-ExtraBold.ttf", weight: "900" },
];

let cargadas = false;

export const cargarFuentes = () => {
  if (cargadas || typeof document === "undefined") return;
  cargadas = true;
  const handle = delayRender("Cargando fuentes Inter y JetBrains Mono");
  Promise.all(
    FUENTES.map(({ family, file, weight }) => {
      const font = new FontFace(family, `url(${staticFile(`fonts/${file}`)})`, { weight });
      return font.load().then((f) => document.fonts.add(f));
    })
  )
    .then(() => continueRender(handle))
    .catch((err) => {
      console.error("No se pudieron cargar las fuentes", err);
      continueRender(handle);
    });
};
