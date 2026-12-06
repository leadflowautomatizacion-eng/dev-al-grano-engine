import React from "react";
import {
  AbsoluteFill,
  Img,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

export type TestShortProps = {
  titulo: string;
  guion: string;
  imagenUrl?: string;
  imagenes?: string[];
};

type TipoEntidad = "PERSONA / FIGURA PÚBLICA" | "MARCA / EMPRESA" | "ACTUALIDAD / ANÁLISIS";

type PerfilUniversal = {
  entidad: string;
  tipo: TipoEntidad;
  iniciales: string;
  acento: string;
  secundario: string;
  fondoA: string;
  fondoB: string;
  galeria: string[];
};

const BASE_CONOCIDA: {
  keywords: string[];
  nombre: string;
  tipo: TipoEntidad;
  acento: string;
  secundario: string;
  fondoA: string;
  fondoB: string;
  galeria: string[];
}[] = [
  {
    keywords: ["elon musk", "musk", "tesla", "spacex", "x.com"],
    nombre: "ELON MUSK / TESLA & SPACEX",
    tipo: "PERSONA / FIGURA PÚBLICA",
    acento: "#38BDF8",
    secundario: "#F87171",
    fondoA: "#071528",
    fondoB: "#030711",
    galeria: [
      "https://images.unsplash.com/photo-1517976487492-5750f3195933?auto=format&fit=crop&w=1200&q=80",
      "https://images.unsplash.com/photo-1560958089-b8a1929cea89?auto=format&fit=crop&w=1200&q=80",
      "https://images.unsplash.com/photo-1451187580459-43490279c0fa?auto=format&fit=crop&w=1200&q=80",
    ],
  },
  {
    keywords: ["sam altman", "altman", "openai", "chatgpt", "gpt"],
    nombre: "SAM ALTMAN / OPENAI",
    tipo: "PERSONA / FIGURA PÚBLICA",
    acento: "#34D399",
    secundario: "#22D3EE",
    fondoA: "#06211A",
    fondoB: "#030B09",
    galeria: [
      "https://images.unsplash.com/photo-1677442136019-21780ecad995?auto=format&fit=crop&w=1200&q=80",
      "https://images.unsplash.com/photo-1620712943543-bcc4688e7485?auto=format&fit=crop&w=1200&q=80",
      "https://images.unsplash.com/photo-1518770660439-4636190af475?auto=format&fit=crop&w=1200&q=80",
    ],
  },
  {
    keywords: ["tim cook", "apple", "iphone", "mac", "macbook", "ipad"],
    nombre: "APPLE",
    tipo: "MARCA / EMPRESA",
    acento: "#F8FAFC",
    secundario: "#38BDF8",
    fondoA: "#0A111E",
    fondoB: "#04070D",
    galeria: [
      "https://images.unsplash.com/photo-1510557880182-3d4d3cba35a5?auto=format&fit=crop&w=1200&q=80",
      "https://images.unsplash.com/photo-1517336714731-489689fd1ca8?auto=format&fit=crop&w=1200&q=80",
      "https://images.unsplash.com/photo-1491933382434-500287f9b54b?auto=format&fit=crop&w=1200&q=80",
    ],
  },
  {
    keywords: ["mark zuckerberg", "zuckerberg", "facebook", "meta", "instagram"],
    nombre: "META / FACEBOOK",
    tipo: "MARCA / EMPRESA",
    acento: "#3B82F6",
    secundario: "#22D3EE",
    fondoA: "#07142B",
    fondoB: "#030812",
    galeria: [
      "https://images.unsplash.com/photo-1611162617474-5b21e879e113?auto=format&fit=crop&w=1200&q=80",
      "https://images.unsplash.com/photo-1522071820081-009f0129c71c?auto=format&fit=crop&w=1200&q=80",
      "https://images.unsplash.com/photo-1551288049-bebda4e38f71?auto=format&fit=crop&w=1200&q=80",
    ],
  },
  {
    keywords: ["jensen huang", "huang", "nvidia", "cuda", "gpu"],
    nombre: "NVIDIA",
    tipo: "MARCA / EMPRESA",
    acento: "#4ADE80",
    secundario: "#22D3EE",
    fondoA: "#072011",
    fondoB: "#030B06",
    galeria: [
      "https://images.unsplash.com/photo-1591799264318-7e6ef8ddb7ea?auto=format&fit=crop&w=1200&q=80",
      "https://images.unsplash.com/photo-1518770660439-4636190af475?auto=format&fit=crop&w=1200&q=80",
      "https://images.unsplash.com/photo-1550751827-4bd374c3f58b?auto=format&fit=crop&w=1200&q=80",
    ],
  },
  {
    keywords: ["sony", "playstation", "ps5", "bravia", "alpha"],
    nombre: "SONY",
    tipo: "MARCA / EMPRESA",
    acento: "#E2E8F0",
    secundario: "#818CF8",
    fondoA: "#0E1022",
    fondoB: "#05060D",
    galeria: [
      "https://images.unsplash.com/photo-1606813907291-d86efa9b94db?auto=format&fit=crop&w=1200&q=80",
      "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?auto=format&fit=crop&w=1200&q=80",
      "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=1200&q=80",
    ],
  },
];

const GALERIA_RESPALDO: Record<TipoEntidad, string[]> = {
  "PERSONA / FIGURA PÚBLICA": [
    "https://images.unsplash.com/photo-1507679799987-c73779587ccf?auto=format&fit=crop&w=1200&q=80",
    "https://images.unsplash.com/photo-1551836022-d5d88e9218df?auto=format&fit=crop&w=1200&q=80",
    "https://images.unsplash.com/photo-1504384308090-c894fdcc538d?auto=format&fit=crop&w=1200&q=80",
  ],
  "MARCA / EMPRESA": [
    "https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?auto=format&fit=crop&w=1200&q=80",
    "https://images.unsplash.com/photo-1460925895917-afdab827c52f?auto=format&fit=crop&w=1200&q=80",
    "https://images.unsplash.com/photo-1551288049-bebda4e38f71?auto=format&fit=crop&w=1200&q=80",
  ],
  "ACTUALIDAD / ANÁLISIS": [
    "https://images.unsplash.com/photo-1504711434969-e33886168f5c?auto=format&fit=crop&w=1200&q=80",
    "https://images.unsplash.com/photo-1518770660439-4636190af475?auto=format&fit=crop&w=1200&q=80",
    "https://images.unsplash.com/photo-1451187580459-43490279c0fa?auto=format&fit=crop&w=1200&q=80",
  ],
};

function extraerIniciales(texto: string): string {
  const palabras = texto
    .replace(/[^a-zA-ZÁÉÍÓÚÜÑáéíóúüñ0-9\s]/g, " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (palabras.length === 0) return "DG";
  if (palabras.length === 1) return palabras[0].slice(0, 2).toUpperCase();
  return `${palabras[0][0]}${palabras[1][0]}`.toUpperCase();
}

function detectarSujetoUniversal(
  titulo: string,
  guion: string,
  imagenUrl?: string,
  imagenes?: string[]
): PerfilUniversal {
  const textoCompleto = `${titulo} ${guion}`;
  const minusculas = textoCompleto.toLowerCase();

  const externas = [
    ...(imagenUrl ? [imagenUrl.trim()] : []),
    ...(Array.isArray(imagenes) ? imagenes.map((u) => (u ?? "").trim()) : []),
  ].filter(Boolean);

  for (const entrada of BASE_CONOCIDA) {
    if (entrada.keywords.some((k) => minusculas.includes(k))) {
      return {
        entidad: entrada.nombre,
        tipo: entrada.tipo,
        iniciales: extraerIniciales(entrada.nombre),
        acento: entrada.acento,
        secundario: entrada.secundario,
        fondoA: entrada.fondoA,
        fondoB: entrada.fondoB,
        galeria: externas.length > 0 ? externas : entrada.galeria,
      };
    }
  }

  // Detección heurística para cualquier nombre propio o marca desconocida en el texto
  const tokens = textoCompleto
    .replace(/[^a-zA-ZÁÉÍÓÚÜÑáéíóúüñ0-9\s]/g, " ")
    .split(/\s+/)
    .filter((w) => w.length > 1);

  const mayusculas = tokens.filter((w, idx) => {
    const esInicio = idx === 0;
    const primeraMayus = /^[A-ZÁÉÍÓÚÜÑ][a-zà-ÿ0-9]+/.test(w);
    const todoMayus = /^[A-ZÁÉÍÓÚÜÑ0-9]{2,}$/.test(w);
    return (!esInicio && primeraMayus) || todoMayus;
  });

  const sujetoDetectado =
    mayusculas.slice(0, 2).join(" ").toUpperCase() ||
    tokens.slice(0, 2).join(" ").toUpperCase() ||
    "ANÁLISIS GLOBAL";

  const parecePersona =
    /\b(ceo|fundador|presidente|ministro|rey|actor|cantante|jugador|director|líder|lider|entrevista|dice|anuncia)\b/i.test(
      textoCompleto
    ) ||
    (/^[A-ZÁÉÍÓÚÜÑ][a-zà-ÿ]+$/.test(mayusculas[0] ?? "") &&
      /^[A-ZÁÉÍÓÚÜÑ][a-zà-ÿ]+$/.test(mayusculas[1] ?? ""));

  const pareceEmpresa =
    /\b(empresa|marca|compañía|compania|corporación|corporacion|startup|acción|accion|bolsa|mercado|producto|lanzamiento)\b/i.test(
      textoCompleto
    );

  const tipo: TipoEntidad = parecePersona
    ? "PERSONA / FIGURA PÚBLICA"
    : pareceEmpresa
      ? "MARCA / EMPRESA"
      : "ACTUALIDAD / ANÁLISIS";

  const paletas = [
    { acento: "#22D3EE", secundario: "#818CF8", fondoA: "#071426", fondoB: "#040812" },
    { acento: "#F59E0B", secundario: "#38BDF8", fondoA: "#211505", fondoB: "#090602" },
    { acento: "#A78BFA", secundario: "#34D399", fondoA: "#130B29", fondoB: "#05040C" },
    { acento: "#FB7185", secundario: "#FBBF24", fondoA: "#220912", fondoB: "#090306" },
  ];

  let hash = 0;
  for (let i = 0; i < sujetoDetectado.length; i++) {
    hash = (hash * 33 + sujetoDetectado.charCodeAt(i)) >>> 0;
  }
  const paleta = paletas[hash % paletas.length];

  return {
    entidad: sujetoDetectado,
    tipo,
    iniciales: extraerIniciales(sujetoDetectado),
    acento: paleta.acento,
    secundario: paleta.secundario,
    fondoA: paleta.fondoA,
    fondoB: paleta.fondoB,
    galeria: externas.length > 0 ? externas : GALERIA_RESPALDO[tipo],
  };
}

export const TestShort: React.FC<TestShortProps> = ({
  titulo,
  guion,
  imagenUrl,
  imagenes,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames, width, height } = useVideoConfig();

  const safeTitle = (titulo ?? "").trim() || "DEV AL GRANO";
  const safeScript = (guion ?? "").trim();

  const isVertical = height > width;
  const safeFps = Math.max(1, fps);
  const safeDuration = Math.max(1, durationInFrames - 1);
  const timeSec = frame / safeFps;

  const perfil = detectarSujetoUniversal(safeTitle, safeScript, imagenUrl, imagenes);

  const entrySpring = spring({
    frame,
    fps: safeFps,
    config: { damping: 16, stiffness: 175, mass: 0.78 },
  });

  const progress = interpolate(frame, [0, safeDuration], [0, 100], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const totalFotos = perfil.galeria.length;
  const framesPorFoto = Math.max(
    15,
    Math.floor(durationInFrames / Math.max(1, totalFotos))
  );
  const indiceFoto = Math.floor(frame / framesPorFoto) % totalFotos;
  const fotoActual = perfil.galeria[indiceFoto];
  const frameLocal = frame % framesPorFoto;

  const zoom = interpolate(frameLocal, [0, framesPorFoto], [1.02, 1.12], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const driftX = Math.sin(timeSec * 0.7) * 14;
  const driftY = Math.cos(timeSec * 0.55) * 10;

  const scale = interpolate(entrySpring, [0, 1], [0.96, 1]);
  const translateY = interpolate(entrySpring, [0, 1], [14, 0]);

  const titleFontSize =
    safeTitle.length > 52
      ? isVertical
        ? 42
        : 40
      : safeTitle.length > 26
        ? isVertical
          ? 54
          : 50
        : isVertical
          ? 66
          : 60;

  const scriptFontSize =
    safeScript.length > 140
      ? isVertical
        ? 23
        : 21
      : safeScript.length > 70
        ? isVertical
          ? 29
          : 26
        : isVertical
          ? 34
          : 31;

  return (
    <AbsoluteFill
      style={{
        background: `linear-gradient(155deg, ${perfil.fondoA} 0%, ${perfil.fondoB} 100%)`,
        overflow: "hidden",
        justifyContent: "center",
        alignItems: "center",
        padding: isVertical ? "52px 30px" : "38px 52px",
        fontFamily: "'Segoe UI', Inter, Roboto, Helvetica, Arial, sans-serif",
      }}
    >
      {/* Fondo ambiental difuminado */}
      {fotoActual ? (
        <AbsoluteFill style={{ opacity: 0.2 }}>
          <Img
            src={fotoActual}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              transform: `scale(${zoom * 1.06}) translate(${driftX}px, ${driftY}px)`,
              filter: "blur(7px)",
            }}
          />
        </AbsoluteFill>
      ) : null}

      {/* Contenedor principal */}
      <div
        style={{
          position: "relative",
          width: "100%",
          maxWidth: isVertical ? 980 : 1220,
          borderRadius: 28,
          padding: isVertical ? "32px 28px 28px" : "32px 42px 28px",
          background:
            "linear-gradient(155deg, rgba(10, 15, 26, 0.92) 0%, rgba(5, 8, 15, 0.97) 100%)",
          border: `1.5px solid ${perfil.acento}`,
          boxShadow:
            "0 32px 90px rgba(0, 0, 0, 0.85), inset 0 1px 0 rgba(255, 255, 255, 0.1)",
          transform: `translateY(${translateY}px) scale(${scale})`,
          overflow: "hidden",
        }}
      >
        {/* Cabecera de sujeto / marca / personaje */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            gap: 14,
            marginBottom: 20,
            flexWrap: "wrap",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
            <div
              style={{
                width: 48,
                height: 48,
                borderRadius: 14,
                backgroundColor: "rgba(255, 255, 255, 0.06)",
                border: `1.5px solid ${perfil.acento}`,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                color: "#FFFFFF",
                fontSize: 18,
                fontWeight: 900,
                letterSpacing: "0.06em",
              }}
            >
              {perfil.iniciales}
            </div>

            <div>
              <div
                style={{
                  color: "#FFFFFF",
                  fontSize: 18,
                  fontWeight: 900,
                  letterSpacing: "0.12em",
                }}
              >
                {perfil.entidad}
              </div>
              <div
                style={{
                  color: perfil.secundario,
                  fontSize: 11,
                  fontWeight: 800,
                  letterSpacing: "0.14em",
                  marginTop: 2,
                }}
              >
                {perfil.tipo}
              </div>
            </div>
          </div>

          <span
            style={{
              color: "#94A3B8",
              fontSize: 13,
              fontWeight: 700,
              letterSpacing: "0.12em",
            }}
          >
            {indiceFoto + 1}/{totalFotos} · {Math.round(progress)}%
          </span>
        </div>

        {/* Ventana visual + Contenido */}
        <div
          style={{
            display: "flex",
            flexDirection: isVertical ? "column" : "row",
            alignItems: "center",
            gap: isVertical ? 20 : 32,
          }}
        >
          <div
            style={{
              position: "relative",
              flexShrink: 0,
              width: isVertical ? "100%" : 460,
              height: isVertical ? 300 : 280,
              borderRadius: 20,
              overflow: "hidden",
              border: `1px solid ${perfil.secundario}`,
              backgroundColor: "#090D16",
            }}
          >
            {fotoActual ? (
              <Img
                src={fotoActual}
                style={{
                  width: "100%",
                  height: "100%",
                  objectFit: "cover",
                  transform: `scale(${zoom}) translate(${driftX * 0.5}px, ${driftY * 0.5}px)`,
                }}
              />
            ) : null}
          </div>

          <div style={{ flex: 1, minWidth: 0, width: "100%" }}>
            <h1
              style={{
                margin: 0,
                color: "#FFFFFF",
                fontSize: titleFontSize,
                fontWeight: 900,
                lineHeight: 1.1,
                letterSpacing: "-0.025em",
                wordBreak: "break-word",
              }}
            >
              {safeTitle}
            </h1>

            {safeScript ? (
              <p
                style={{
                  margin: "16px 0 0",
                  color: "#CBD5E1",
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

        {/* Barra inferior de progreso */}
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            bottom: 0,
            height: 5,
            backgroundColor: "rgba(255, 255, 255, 0.08)",
          }}
        >
          <div
            style={{
              height: "100%",
              width: `${progress}%`,
              backgroundColor: perfil.acento,
            }}
          />
        </div>
      </div>
    </AbsoluteFill>
  );
};
