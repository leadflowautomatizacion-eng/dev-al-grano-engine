#!/usr/bin/env python3
"""Dev Al Grano — radar viral semanal: vídeos destacados en inglés del nicho + textos clave.

Nicho (CLAUDE.md): Open Source, IA en local sin APIs de pago, herramientas Dev/CLI y análisis
«sin humo» con pruebas reales. Público: devs y técnicos hispanohablantes que quieren 0 $/mes.

Qué hace
  1. Descubrimiento: búsqueda pública de YouTube por consulta (hl=en, gl=US), filtrada por fecha
     de subida y ordenada por visitas. De cada resultado extrae: id, título, canal, vistas,
     duración, fecha relativa («6d ago»), extracto de la descripción y si tiene subtítulos (CC).
  2. Filtro de nicho: idioma inglés, duración mínima, visitas mínimas y relevancia por pilar.
  3. Enriquecimiento opcional (vías oficiales/autorizadas, en este orden):
       · YOUTUBE_API_KEY → YouTube Data API v3: fecha exacta, likes, comentarios, descripción
         completa, tags, idioma y suscriptores del canal.
       · YT_COOKIES=cookies.txt (de TU cuenta) → yt-dlp: descripción completa y capítulos.
       · Sin nada → yt-dlp sin cookies; si YouTube responde «not a bot» se desactiva para el
         resto de la ejecución (no se insiste ni se intenta eludir).
  4. Transcripción en inglés (youtube-transcript-api; YT_PROXY opcional). Si YouTube bloquea la
     IP, se desactiva tras el primer bloqueo y los textos clave salen de descripción/extracto.
  5. Textos clave para clonar y adaptar: gancho, frases con datos, herramientas mencionadas,
     capítulos, cierre/veredicto, formato sugerido (largo/short) y ángulo Dev Al Grano.

Uso
  python radar_viral.py                          # 7 días, consultas de los 4 pilares
  python radar_viral.py --dias 3 --top 10
  python radar_viral.py -q "ollama" -q "self-hosted notion alternative"
Salida
  radar/<AAAA-MM-DD>/radar.json   (estructurado, para scripts)
  radar/<AAAA-MM-DD>/RADAR.md     (resumen legible)
  radar/<AAAA-MM-DD>/transcripciones/<id>.txt
  radar/latest.json               (copia del último radar)
Códigos de salida: 0 = con candidatos · 1 = sin candidatos · 2 = todas las búsquedas fallaron
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

# ----------------------------------------------------------------------------- nicho
# Consultas deducidas de CLAUDE.md (4 pilares) y del diccionario fonético del canal.
PILARES: dict[str, dict] = {
    "open_source": {
        "nombre": "Alternativas Open Source a software de pago",
        "consultas": ["open source alternative to", "self-hosted alternative", "free open source software replace",
                      "self hosted apps homelab", "docker compose self hosted"],
        "claves": ["open source", "open-source", "self-hosted", "self hosted", "selfhosted", "alternative",
                   "free", "replace", "homelab", "docker", "foss", "subscription"],
    },
    "ia_local": {
        "nombre": "IA y automatización en local sin pagar APIs",
        "consultas": ["run llm locally", "ollama", "local ai", "llama.cpp", "lm studio",
                      "local ai agent", "whisper local", "stable diffusion local"],
        "claves": ["local", "locally", "offline", "ollama", "llama", "lm studio", "llm", "gguf", "whisper",
                   "stable diffusion", "comfyui", "private", "no api", "agent", "model", "qwen", "mistral",
                   "deepseek", "gemma", "n8n"],
    },
    "cli": {
        "nombre": "Herramientas Dev y CLI al grano",
        "consultas": ["cli tools", "terminal tools developers", "github copilot alternative free",
                      "ai coding assistant open source", "neovim setup", "linux terminal productivity"],
        "claves": ["cli", "terminal", "command line", "shell", "bash", "zsh", "neovim", "vim", "tmux",
                   "copilot", "coding", "developer", "git", "vs code", "rust", "tool"],
    },
    "sin_humo": {
        "nombre": "Análisis sin humo con pruebas reales",
        "consultas": ["local llm benchmark", "gpu vram llm test", "tested honest review ai tool"],
        "claves": ["benchmark", "tested", "test", "vs", "comparison", "honest", "review", "tokens per second",
                   "tok/s", "vram", "gpu", "speed", "faster", "worth it", "real"],
    },
}
# Señales fuera de nicho (dinero fácil, cripto, clickbait de "AI influencer"...)
FUERA_NICHO = re.compile(r"\b(crypto|bitcoin|forex|trading bot|make money|passive income|side hustle|"
                         r"dropshipping|faceless channel|onlyfans|giveaway|reaction|prank|minecraft|fortnite)\b", re.I)
PALABRAS_EN = re.compile(r"\b(the|and|how|you|with|your|this|for|to|is|in|of|on|why|what|best|free|run)\b", re.I)

RUIDO = re.compile(r"\[(?:music|applause|laughter|inaudible|__|[^\]]{0,20})\]|\((?:music|applause|laughs?)\)|♪+|>>", re.I)
MULETILLAS = re.compile(r"\b(?:um+|uh+|erm|you know,|i mean,)\s*", re.I)
PATROCINIO = re.compile(r"(sponsor|use code|discount|affiliate|patreon|merch|subscribe|join this channel|"
                        r"follow me|my course|newsletter|link in|links? below|\bpromo\b)", re.I)


class Bloqueado(Exception):
    """YouTube ha respondido con un bloqueo anti-bot / IP."""


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)

# ----------------------------------------------------------------------------- utilidades

def _get(url: str, timeout: int = 25, intentos: int = 3) -> str:
    """GET con reintentos y backoff (errores de red / 429 / 5xx). Sin rotar identidades."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    espera = 2.0
    for i in range(intentos):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "ignore")
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < intentos - 1:
                time.sleep(espera); espera *= 2; continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if i < intentos - 1:
                time.sleep(espera); espera *= 2; continue
            raise
    raise RuntimeError("inalcanzable")


def _txt(o) -> str:
    if not o:
        return ""
    if isinstance(o, str):
        return o
    if "simpleText" in o:
        return o["simpleText"]
    return "".join(r.get("text", "") for r in o.get("runs", []))


def parse_vistas(s: str) -> int:
    s = (s or "").lower().replace(",", "").replace("views", "").replace("view", "").strip()
    if not s or s.startswith("no"):
        return 0
    m = re.match(r"([\d.]+)\s*([kmb])?", s)
    if not m:
        return 0
    n = float(m.group(1)) * {"k": 1e3, "m": 1e6, "b": 1e9}.get(m.group(2) or "", 1)
    return int(n)


def parse_duracion(s: str) -> int:
    seg = 0
    for p in re.findall(r"\d+", s or ""):
        seg = seg * 60 + int(p)
    return seg


def parse_relativa(s: str) -> float | None:
    """'6d ago' / '2 days ago' / 'Streamed 3 hours ago' / '1mo ago' -> días."""
    m = re.search(r"(\d+)\s*(seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h|days?|d|weeks?|wks?|w|"
                  r"months?|mo|years?|yrs?|y)\s+ago", s or "", re.I)
    if not m:
        return None
    n, u = int(m.group(1)), m.group(2).lower()
    if u.startswith("mo"):
        return n * 30.0
    if u.startswith("s"):
        return n / 86400
    if u.startswith("m"):
        return n / 1440
    if u.startswith("h"):
        return n / 24
    if u.startswith("d"):
        return float(n)
    if u.startswith("w"):
        return n * 7.0
    return n * 365.0


def filtro_sp(dias: int) -> str:
    """Parámetro sp: orden por visitas + fecha de subida (hoy/semana/mes/año) + solo vídeos."""
    fecha = 2 if dias <= 1 else 3 if dias <= 7 else 4 if dias <= 31 else 5
    raw = bytes([0x08, 0x03, 0x12, 0x04, 0x08, fecha, 0x10, 0x01])
    return urllib.parse.quote(base64.b64encode(raw).decode())


def es_ingles(texto: str) -> bool:
    if not texto:
        return False
    letras = [c for c in texto if c.isalpha()]
    if not letras:
        return False
    ascii_ratio = sum(c.isascii() for c in letras) / len(letras)
    return ascii_ratio > 0.96 and len(PALABRAS_EN.findall(texto)) >= 1 and not re.search(
        r"\b(el|la|los|las|que|para|como|con|cómo|und|der|die|das|pour|avec|não|uma)\b", texto, re.I)


def relevancia(texto: str) -> tuple[float, str, list[str]]:
    """Puntuación de nicho 0..1, pilar dominante y palabras clave encontradas."""
    t = texto.lower()
    mejor, pilar, hits_pilar = 0.0, "", []
    for k, p in PILARES.items():
        hits = sorted({c for c in p["claves"] if re.search(r"(?<![a-z])" + re.escape(c) + r"(?![a-z])", t)})
        s = min(1.0, len(hits) / 3)
        if s > mejor:
            mejor, pilar, hits_pilar = s, k, hits
    if FUERA_NICHO.search(texto):
        mejor *= 0.2
    return round(mejor, 2), pilar, hits_pilar

# ----------------------------------------------------------------------------- 1. descubrimiento

def _video_renderers(o):
    if isinstance(o, dict):
        if "videoRenderer" in o:
            yield o["videoRenderer"]
        for v in o.values():
            yield from _video_renderers(v)
    elif isinstance(o, list):
        for v in o:
            yield from _video_renderers(v)


def buscar_html(consulta: str, dias: int) -> list[dict]:
    url = (f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(consulta)}"
           f"&sp={filtro_sp(dias)}&hl=en&gl=US")
    html = _get(url)
    if "not a bot" in html.lower() and "ytInitialData" not in html:
        raise Bloqueado("búsqueda bloqueada por verificación anti-bot")
    m = re.search(r"(?:var ytInitialData|window\[\"ytInitialData\"\])\s*=\s*(\{.*?\});\s*</script>", html, re.S)
    if not m:
        raise ValueError("ytInitialData no encontrado (cambio de formato de YouTube)")
    out = []
    for v in _video_renderers(json.loads(m.group(1))):
        snippet = " ".join(_txt(s.get("snippetText")) for s in v.get("detailedMetadataSnippets", []))
        badges = " ".join(_txt(b.get("metadataBadgeRenderer", {}).get("label")) for b in v.get("badges", []))
        out.append({
            "id": v.get("videoId"),
            "titulo": _txt(v.get("title")),
            "canal": _txt(v.get("ownerText") or v.get("longBylineText")),
            "vistas": parse_vistas(_txt(v.get("viewCountText"))),
            "duracion_s": parse_duracion(_txt(v.get("lengthText"))),
            "publicado_txt": _txt(v.get("publishedTimeText")),
            "dias": parse_relativa(_txt(v.get("publishedTimeText"))),
            "extracto": snippet.strip(),
            "cc": "CC" in badges,
            "directo": "LIVE" in badges.upper() or not v.get("lengthText"),
        })
    return [x for x in out if x["id"]]


def buscar_ytdlp(consulta: str, n: int, dias: int) -> list[dict]:
    """Respaldo: misma búsqueda (mismo filtro de fecha) vía yt-dlp. No trae fecha relativa."""
    import yt_dlp
    url = (f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(consulta)}"
           f"&sp={filtro_sp(dias)}")
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True,
                           "extract_flat": "in_playlist", "playlistend": n, "logger": _SilentLogger()}) as y:
        res = y.extract_info(url, download=False)
    return [{"id": e["id"], "titulo": e.get("title") or "", "canal": e.get("channel") or e.get("uploader") or "",
             "vistas": e.get("view_count") or 0, "duracion_s": int(e.get("duration") or 0), "publicado_txt": "",
             "dias": None, "extracto": e.get("description") or "", "cc": False, "directo": False}
            for e in (res or {}).get("entries", []) if e and e.get("id")]

# ----------------------------------------------------------------------------- 3. enriquecimiento

def enriquecer_api(videos: list[dict], key: str) -> int:
    """YouTube Data API v3 (oficial). Devuelve nº de vídeos enriquecidos."""
    hechos, canales = 0, {}
    for i in range(0, len(videos), 50):
        lote = videos[i:i + 50]
        url = ("https://www.googleapis.com/youtube/v3/videos?part=snippet,statistics,contentDetails"
               f"&id={','.join(v['id'] for v in lote)}&key={key}")
        data = json.loads(_get(url))
        por_id = {it["id"]: it for it in data.get("items", [])}
        for v in lote:
            it = por_id.get(v["id"])
            if not it:
                continue
            sn, st = it["snippet"], it.get("statistics", {})
            pub = datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00"))
            v.update({
                "publicado": pub.date().isoformat(),
                "dias": round((datetime.now(timezone.utc) - pub).total_seconds() / 86400, 2),
                "vistas": int(st.get("viewCount", v["vistas"]) or 0),
                "likes": int(st["likeCount"]) if "likeCount" in st else None,
                "comentarios": int(st["commentCount"]) if "commentCount" in st else None,
                "descripcion": sn.get("description", ""),
                "tags": (sn.get("tags") or [])[:15],
                "idioma": sn.get("defaultAudioLanguage") or sn.get("defaultLanguage"),
                "channel_id": sn.get("channelId"),
                "fuente_metadatos": "youtube_data_api",
            })
            canales.setdefault(sn.get("channelId"), None)
            hechos += 1
    ids = [c for c in canales if c]
    for i in range(0, len(ids), 50):
        url = f"https://www.googleapis.com/youtube/v3/channels?part=statistics&id={','.join(ids[i:i + 50])}&key={key}"
        for it in json.loads(_get(url)).get("items", []):
            canales[it["id"]] = int(it["statistics"].get("subscriberCount", 0) or 0)
    for v in videos:
        if isinstance(canales.get(v.get("channel_id")), int):
            v["suscriptores"] = canales[v["channel_id"]]
    return hechos


class _SilentLogger:
    def debug(self, m): pass
    def info(self, m): pass
    def warning(self, m): pass
    def error(self, m): pass


class YtDlpDetalle:
    """Detalle con yt-dlp. Con YT_COOKIES usa tu sesión; si YouTube bloquea, se desactiva."""

    def __init__(self) -> None:
        self.activo = True
        c = os.environ.get("YT_COOKIES")
        self.cookies = c if c and Path(c).is_file() else None

    def __call__(self, v: dict) -> bool:
        if not self.activo:
            return False
        import yt_dlp
        opts = {"quiet": True, "no_warnings": True, "skip_download": True, "logger": _SilentLogger()}
        if self.cookies:
            opts["cookiefile"] = self.cookies
        try:
            with yt_dlp.YoutubeDL(opts) as y:
                i = y.extract_info(f"https://www.youtube.com/watch?v={v['id']}", download=False)
        except Exception as e:  # noqa: BLE001
            msg = str(e).lower()
            if "not a bot" in msg or "sign in to confirm" in msg or "429" in msg:
                self.activo = False
                log("[radar] yt-dlp: YouTube pide verificación anti-bot"
                    f"{' (cookies inválidas o caducadas)' if self.cookies else ''} → detalle desactivado; "
                    "se usan los datos de la búsqueda.")
            else:
                log(f"  · {v['id']}: sin detalle ({str(e)[:80]})")
            return False
        up = i.get("upload_date")
        v.update({
            "publicado": f"{up[:4]}-{up[4:6]}-{up[6:]}" if up else v.get("publicado"),
            "vistas": i.get("view_count") or v["vistas"],
            "likes": i.get("like_count"), "comentarios": i.get("comment_count"),
            "suscriptores": i.get("channel_follower_count"),
            "descripcion": i.get("description") or "", "tags": (i.get("tags") or [])[:15],
            "idioma": i.get("language"),
            "capitulos": [{"inicio_s": int(c["start_time"]), "titulo": c["title"]} for c in i.get("chapters") or []],
            "fuente_metadatos": "yt-dlp" + ("+cookies" if self.cookies else ""),
        })
        if up:
            pub = datetime.strptime(up, "%Y%m%d").replace(tzinfo=timezone.utc)
            v["dias"] = max(0.25, round((datetime.now(timezone.utc) - pub).total_seconds() / 86400, 2))
        return True

# ----------------------------------------------------------------------------- 4. transcripción

class Transcriptor:
    """youtube-transcript-api con cortocircuito: tras un bloqueo de IP no se insiste."""

    def __init__(self) -> None:
        self.activo, self.motivo = True, ""

    def __call__(self, video_id: str) -> str | None:
        if not self.activo:
            return None
        from youtube_transcript_api import YouTubeTranscriptApi
        langs = ["en", "en-US", "en-GB"]
        try:
            if hasattr(YouTubeTranscriptApi, "get_transcript") and not hasattr(YouTubeTranscriptApi, "fetch"):
                partes = [s["text"] for s in YouTubeTranscriptApi.get_transcript(video_id, languages=langs)]  # 0.6.x
            else:
                proxy = os.environ.get("YT_PROXY")
                if proxy:
                    from youtube_transcript_api.proxies import GenericProxyConfig
                    api = YouTubeTranscriptApi(proxy_config=GenericProxyConfig(http_url=proxy, https_url=proxy))
                else:
                    api = YouTubeTranscriptApi()
                partes = [s.text for s in api.fetch(video_id, languages=langs)]
        except Exception as e:  # noqa: BLE001
            nombre = type(e).__name__
            if nombre in ("IpBlocked", "RequestBlocked", "TooManyRequests"):
                self.activo, self.motivo = False, nombre
                log(f"[radar] transcripciones: YouTube bloquea esta IP ({nombre}) → se usan descripción/extracto.")
            else:
                log(f"  · {video_id}: sin transcripción ({nombre})")
            return None
        return limpiar(partes)


def limpiar(partes: list[str]) -> str:
    out, previo = [], ""
    for p in partes:
        p = RUIDO.sub(" ", p.replace("\n", " "))
        p = MULETILLAS.sub("", p)
        p = re.sub(r"\s+", " ", p).strip()
        if not p or p == previo:
            continue
        if previo and p.startswith(previo):                # subtítulos automáticos acumulativos
            out[-1] = p
        else:
            a, b = previo.split(), p.split()               # solape entre líneas consecutivas
            k = next((k for k in range(min(len(a), len(b), 12), 1, -1) if a[-k:] == b[:k]), 0)
            out.append(" ".join(b[k:]) if k else p)
        previo = p
    texto = " ".join(out)
    texto = re.sub(r"\b(\w+)( \1\b)+", r"\1", texto, flags=re.I)
    texto = re.sub(r"\s+([,.!?])", r"\1", texto)
    frases = re.split(r"(?<=[.!?])\s+", texto)
    return "\n\n".join(" ".join(frases[i:i + 5]) for i in range(0, len(frases), 5)).strip()

# ----------------------------------------------------------------------------- 5. textos clave

def _terminos_canal() -> list[str]:
    try:
        d = json.loads((ROOT / "diccionario_fonetico.json").read_text(encoding="utf-8"))
        return sorted(d["terminos"], key=len, reverse=True)
    except Exception:  # noqa: BLE001
        return []


TERMINOS = _terminos_canal()
DATO = re.compile(r"\d[\d.,]*\s*(%|x\b|gb|mb|tb|ms|s\b|seconds|tokens?|tok/s|fps|\$|usd|dollars?|hours?|minutes?|"
                  r"times|k\b|b\b)|\$\s?\d|\bfree\b|\bfaster\b|\bslower\b|\bcheaper\b|\bvs\.?\b", re.I)
GANCHO_EN = re.compile(r"\b(stop|never|nobody|everyone|secret|replace|killed|better than|free|without paying|"
                       r"you don't need|instead of|mistake|changed|insane|finally)\b", re.I)


def _frases(texto: str) -> list[str]:
    texto = re.sub(r"https?://\S+", " ", texto or "")
    lineas = [ln.strip() for ln in texto.splitlines()]
    lineas = [ln for ln in lineas if ln and not re.match(r"^\(?\d{1,2}:\d{2}", ln) and not ln.startswith("#")]
    texto = re.sub(r"\s*(?:\d{1,2}:)?\d{1,2}:\d{2}\s*[-–—]?\s*", ". ", " ".join(lineas))   # marcas de tiempo
    texto = re.sub(r"#\w+", " ", texto).replace("\xa0", " ").replace("...", ".").replace("…", ".")
    frases = re.split(r"(?<=[.!?:])\s+", re.sub(r"\s+", " ", texto))
    return [f.strip(" .") + "." for f in frases
            if 25 <= len(f.strip()) <= 320 and not PATROCINIO.search(f) and not re.search(r"instagram|twitter|tiktok|discord", f, re.I)]


def capitulos_desc(desc: str) -> list[dict]:
    caps = []
    for ln in (desc or "").splitlines():
        m = re.match(r"^\s*\(?((?:\d{1,2}:)?\d{1,2}:\d{2})\)?\s*[-–—|:]?\s*(.+)$", ln)
        if m:
            caps.append({"inicio_s": parse_duracion(m.group(1)), "titulo": m.group(2).strip()[:90]})
    if len(caps) >= 3 and caps[0]["inicio_s"] == 0:
        return caps
    # capítulos en una sola línea (extracto de búsqueda): "00:00 - Intro 01:45 - First Look ..."
    en_linea = re.findall(r"((?:\d{1,2}:)?\d{1,2}:\d{2})\s*[-–—]?\s*([^\d#][^#]*?)(?=\s+(?:\d{1,2}:)?\d{1,2}:\d{2}|\s*#|\s*\.\.\.|\s*…|$)",
                          desc or "")
    caps = [{"inicio_s": parse_duracion(t), "titulo": x.strip(" .-")[:90]} for t, x in en_linea if x.strip(" .-")]
    return caps if len(caps) >= 2 else []


GENERICOS = {"Software", "Hardware", "Cloud", "Token", "Framework", "Backend", "Frontend", "Workflow", "Shell",
             "Prompt", "Benchmark", "Streaming", "Short", "Shorts", "YouTube", "Open Source", "API", "CLI", "LLM",
             "GPU", "CPU", "RAM", "VRAM", "Self-hosted", "Homelab", "Windows", "Linux", "macOS"}
EMPH = {"INSANE", "THIS", "BEST", "IS", "LOCAL", "BLIND", "FREE", "NEW", "VS", "AND", "THE", "FULL", "NOT", "HOW",
        "WHY", "STOP", "NEVER", "ALL", "YOUR", "NOW", "JUST", "REAL", "TESTED", "AI", "MCP", "RAG", "OS", "PC"}
TOKEN_TEMA = re.compile(r"\b([A-Z][a-zA-Z]+(?:[- ]?\d+(?:\.\d+)?)(?:\s?\d+B)?|[a-z]+[A-Z]\w+|[A-Z][a-z]+[A-Z]\w*|"
                        r"[A-Z][A-Za-z]+\.(?:cpp|js|ai|io)|[A-Z]{2,}[a-z]*[A-Z0-9]\w*)\b")


COMUNES_EN = {"than", "top", "best", "day", "days", "part", "episode", "season", "under", "over", "only", "for",
              "with", "in", "on", "the", "this", "that", "every", "after", "before", "about", "from", "into", "your",
              "local", "model", "models", "agent", "agents", "update", "video", "review", "test", "tested", "first",
              "full", "free", "here", "what", "when", "why", "how", "just", "will", "they", "their", "there", "these",
              "most", "more", "less", "better", "people", "time", "times", "years", "week", "today", "tutorial",
              "guide", "beginner", "beginners", "course", "build", "using", "make", "made", "meet", "project",
              "discover", "learn", "get", "join", "thanks", "check", "watch", "news", "version", "level", "speed",
              "comparison", "setup", "install", "tools", "tool", "apps", "app", "server", "open", "source", "creator",
              "yeah", "okay", "well", "also", "because", "really", "actually", "something", "everything"}


def _es_nombre(m: str) -> bool:
    letras = re.sub(r"[^A-Za-z]", "", m)
    if len(letras) < 3 or m.upper() in EMPH or m.lower() in {g.lower() for g in GENERICOS}:
        return False
    if letras.lower() in COMUNES_EN or re.match(r"([A-Za-z]+)", m).group(1).lower() in COMUNES_EN:
        return False
    if m.isupper() and not re.search(r"\d", m):            # ÉNFASIS en mayúsculas, no un producto
        return len(m) <= 4 and m.upper() not in EMPH and any(t.upper() == m for t in TERMINOS)
    return True


def temas_titulo(titulo: str) -> list[str]:
    """Nombres de producto/modelo en el título (Qwen4, Qwen 4 35B, LiberNT, llama.cpp…)."""
    out = [m.strip() for m in TOKEN_TEMA.findall(titulo or "") if _es_nombre(m.strip())]
    for t in TERMINOS:
        if t not in GENERICOS and re.search(r"(?<![\w.])" + re.escape(t) + r"(?!\w)", titulo or "", re.I):
            out.append(t)
    vistos, res = set(), []
    for o in out:
        k = clave_tema(o)
        if k not in vistos:
            vistos.add(k); res.append(o)
    return res


def clave_tema(t: str) -> str:
    """'Qwen 4 35B' / 'Qwen4' / 'Qwen-4' -> 'qwen4' (familia del producto)."""
    m = re.match(r"([a-zA-Z.]+)[- ]?(\d+)", t.strip())
    return (m.group(1) + m.group(2)).lower() if m else re.sub(r"\s+", "", t.lower())


def herramientas(texto: str, titulo: str = "") -> list[str]:
    encontrados: list[str] = [t for t in temas_titulo(titulo)]
    for t in TERMINOS:
        if t in GENERICOS:
            continue
        if re.search(r"(?<![\w.])" + re.escape(t) + r"(?![\w])", texto, re.I) and \
                not any(t.lower() in e.lower() for e in encontrados):
            encontrados.append(t)
    # nombres propios repetidos (posibles herramientas que no están en el diccionario)
    cand = re.findall(r"(?<![.!?]\s)(?<!^)\b([A-Z][a-z]+[A-Z]\w*|[A-Z][a-z]{2,}\.(?:js|ai|cpp|io)|[A-Z][a-z]{3,}|[A-Z]{2,6}\d*)\b",
                      texto)
    comunes = {"AI", "API", "I", "OK", "USA", "CEO", "PC", "UI", "URL", "PDF", "FAQ", "TL", "DR", "YT", "TV", "AM", "PM"} | EMPH
    freq: dict[str, int] = {}
    for c in cand:
        if c not in comunes:
            freq[c] = freq.get(c, 0) + 1
    for c, n in sorted(freq.items(), key=lambda x: -x[1]):
        if n >= 2 and _es_nombre(c) and not any(clave_tema(c) == clave_tema(e) for e in encontrados):
            encontrados.append(c)
    return encontrados[:15]


def textos_clave(v: dict, transcripcion: str | None) -> dict:
    base = transcripcion or v.get("descripcion") or v.get("extracto") or ""
    fuente = "transcripcion" if transcripcion else ("descripcion" if v.get("descripcion") else "extracto_busqueda")
    frases = _frases(base)
    todo = " ".join([v["titulo"], v.get("descripcion") or v.get("extracto") or "", transcripcion or ""])
    puntuadas = []
    for i, f in enumerate(frases):
        s = 2 * len(DATO.findall(f)) + len(GANCHO_EN.findall(f)) + \
            sum(1 for t in TERMINOS if re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", f, re.I))
        puntuadas.append((s, i, f))
    top = sorted(sorted(puntuadas, key=lambda x: -x[0])[:7], key=lambda x: x[1])
    return {
        "fuente": fuente,
        "gancho_original": " ".join(frases[:2]) if transcripcion else (frases[0] if frases else v["titulo"]),
        "frases_clave": [f for s, _, f in top if s > 0] or [f for _, _, f in top[:3]],
        "datos_y_cifras": [f for f in frases if DATO.search(f) and re.search(r"\d", f)][:6],
        "cierre_original": " ".join(frases[-2:]) if transcripcion and len(frases) > 4 else None,
        "herramientas": herramientas(todo, v["titulo"]),
        "hashtags": sorted(set(re.findall(r"#(\w{3,30})", v.get("descripcion") or v.get("extracto") or "")))[:10],
        "capitulos": v.get("capitulos") or capitulos_desc(v.get("descripcion") or ""),
    }


def adaptacion(v: dict, tc: dict) -> dict:
    """Ficha para clonar el vídeo en formato Dev Al Grano (sin inventar datos)."""
    formato = "largo" if (v["duracion_s"] or 0) >= 300 else "short"
    tools = ", ".join(tc["herramientas"][:4]) or "la herramienta del vídeo"
    return {
        "pilar": PILARES.get(v["pilar"], {}).get("nombre", ""),
        "formato_sugerido": formato,
        "short_puente": formato == "largo",
        "angulo_dev_al_grano": f"{tools}: probado en local, en español, sin humo y a 0 $/mes",
        "checklist": [
            "Reproducir la prueba en tu máquina (comandos y cifras propias; no copiar números)",
            "Gancho en 0–15 s sin saludo, con el dato más fuerte ya verificado por ti",
            "Bucle abierto cada 90–120 s y cambio visual cada 4–6 s" if formato == "largo" else
            "Short nativo de 30–50 s con puente al vídeo largo",
            "Veredicto final propio (¿merece la pena frente a la opción de pago?)",
            "Añadir términos nuevos a diccionario_fonetico.json o al campo 'fonetica' del episodio",
        ],
    }

# ----------------------------------------------------------------------------- main

def puntuar(v: dict) -> None:
    dias = v.get("dias")
    vpd = v["vistas"] / max(0.5, dias if dias is not None else 3.5)
    eng = None
    if v.get("likes") is not None and v["vistas"]:
        eng = ((v.get("likes") or 0) + 3 * (v.get("comentarios") or 0)) / v["vistas"]
    outlier = v["vistas"] / max(1000, v["suscriptores"]) if v.get("suscriptores") else None
    v["vistas_dia"] = round(vpd)
    v["engagement"] = round(eng, 4) if eng is not None else None
    v["ratio_vistas_suscriptores"] = round(outlier, 2) if outlier is not None else None
    v["score_viral"] = round(vpd * (0.4 + v["relevancia"]) * (1 + 10 * (eng or 0)) * (1 + min(outlier or 0, 5)), 1)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-q", "--consulta", action="append", help="consulta (repetible); sustituye a las de los pilares")
    ap.add_argument("--pilar", choices=list(PILARES), action="append", help="limitar a uno o varios pilares")
    ap.add_argument("--dias", type=int, default=7)
    ap.add_argument("--min-vistas", type=int, default=3000)
    ap.add_argument("--min-dur", type=int, default=60, help="segundos (0 para incluir Shorts)")
    ap.add_argument("--max-dur", type=int, default=5400, help="segundos (descarta cursos/directos larguísimos)")
    ap.add_argument("--max-por-tema", type=int, default=2, help="máx. vídeos del mismo producto/modelo")
    ap.add_argument("--min-por-pilar", type=int, default=2, help="cupo mínimo por pilar si hay candidatos")
    ap.add_argument("--min-relevancia", type=float, default=0.34)
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--max-por-canal", type=int, default=2)
    ap.add_argument("--pausa", type=float, default=1.0, help="segundos entre búsquedas")
    ap.add_argument("--sin-transcripcion", action="store_true")
    ap.add_argument("--out", default="radar")
    args = ap.parse_args()

    ahora = datetime.now(timezone.utc)
    if args.consulta:
        consultas = [(c, "") for c in args.consulta]
    else:
        consultas = [(c, k) for k, p in PILARES.items() if not args.pilar or k in args.pilar for c in p["consultas"]]

    # 1. descubrimiento
    vistos: dict[str, dict] = {}
    fallos, bloqueos = 0, 0
    for n, (c, pilar_q) in enumerate(consultas):
        try:
            try:
                try:
                    res = buscar_html(c, args.dias)
                except (ValueError, json.JSONDecodeError):
                    time.sleep(2 * args.pausa)                 # respuesta incompleta: un reintento
                    res = buscar_html(c, args.dias)
            except (ValueError, json.JSONDecodeError) as e:
                log(f"[radar] '{c}': {e} → respaldo yt-dlp (mismo filtro de fecha)")
                res = buscar_ytdlp(c, 20, args.dias)
            for r in res:
                r["consulta"], r["pilar_consulta"] = c, pilar_q
                vistos.setdefault(r["id"], r)
            log(f"[radar] '{c}': {len(res)} resultados")
        except Bloqueado as e:
            bloqueos += 1
            fallos += 1
            log(f"[radar] '{c}': {e}")
            if bloqueos >= 2:
                log("[radar] búsquedas bloqueadas repetidamente: se detiene el descubrimiento.")
                fallos = len(consultas) if not vistos else fallos
                break
        except Exception as e:  # noqa: BLE001
            fallos += 1
            log(f"[radar] '{c}': búsqueda falló ({type(e).__name__}: {str(e)[:80]})")
        if n < len(consultas) - 1:
            time.sleep(args.pausa)
    if not vistos and fallos >= len(consultas):
        log("[radar] ERROR: todas las búsquedas fallaron.")
        return 2

    # 2. filtro de nicho
    candidatos = []
    descartes = {"directo": 0, "fecha": 0, "vistas": 0, "duracion": 0, "idioma": 0, "nicho": 0}
    for v in vistos.values():
        motivo = ("directo" if v["directo"] else
                  "fecha" if v["dias"] is not None and v["dias"] > args.dias + 1 else
                  "vistas" if v["vistas"] < args.min_vistas else
                  "duracion" if not args.min_dur <= v["duracion_s"] <= args.max_dur else
                  "idioma" if not es_ingles(f"{v['titulo']} {v['extracto']}") else None)
        if motivo:
            descartes[motivo] += 1
            continue
        rel, pilar, hits = relevancia(f"{v['titulo']} {v['extracto']}")
        if rel < args.min_relevancia:
            descartes["nicho"] += 1
            continue
        v.update({"relevancia": rel, "pilar": pilar or v["pilar_consulta"], "claves_nicho": hits,
                  "url": f"https://www.youtube.com/watch?v={v['id']}", "fuente_metadatos": "busqueda_youtube",
                  "publicado": (ahora - timedelta(days=v["dias"])).date().isoformat() if v["dias"] is not None else None,
                  "likes": None, "comentarios": None, "suscriptores": None, "descripcion": None, "tags": []})
        puntuar(v)
        candidatos.append(v)
    log(f"[radar] {len(vistos)} vídeos únicos → {len(candidatos)} en nicho · descartes {descartes}")

    # temas calientes: el mismo producto/modelo en ≥3 vídeos del nicho esta semana
    candidatos.sort(key=lambda v: v["score_viral"], reverse=True)
    temas: dict[str, dict] = {}
    for v in candidatos:
        v["temas"] = [clave_tema(t) for t in temas_titulo(v["titulo"])]
        for k in set(v["temas"]):
            t = temas.setdefault(k, {"tema": k, "videos": 0, "vistas": 0, "canales": set(), "mejor": v["url"],
                                     "mejor_titulo": v["titulo"]})
            t["videos"] += 1; t["vistas"] += v["vistas"]; t["canales"].add(v["canal"])
    calientes = sorted((dict(t, canales=len(t["canales"])) for t in temas.values() if len(t["canales"]) >= 3),
                       key=lambda t: -t["vistas"])
    log(f"[radar] temas calientes: {[(t['tema'], t['videos']) for t in calientes[:6]]}")

    # selección diversa: cupo por pilar, luego por score; máx. por canal y por tema
    por_canal: dict[str, int] = {}
    por_tema: dict[str, int] = {}
    seleccion: list[dict] = []

    def cabe(v: dict) -> bool:
        return (v not in seleccion and por_canal.get(v["canal"], 0) < args.max_por_canal and
                all(por_tema.get(k, 0) < args.max_por_tema for k in v["temas"]))

    def tomar(v: dict) -> None:
        seleccion.append(v)
        por_canal[v["canal"]] = por_canal.get(v["canal"], 0) + 1
        for k in v["temas"]:
            por_tema[k] = por_tema.get(k, 0) + 1

    for pil in PILARES:
        for v in [c for c in candidatos if c["pilar"] == pil][: 50]:
            if sum(1 for s in seleccion if s["pilar"] == pil) >= args.min_por_pilar or len(seleccion) >= args.top:
                break
            if cabe(v):
                tomar(v)
    for v in candidatos:
        if len(seleccion) >= args.top:
            break
        if cabe(v):
            tomar(v)

    # 3. enriquecimiento (API oficial → yt-dlp con tus cookies → yt-dlp sin cookies → solo búsqueda)
    fuentes = {"descubrimiento": "búsqueda pública de YouTube"}
    key = os.environ.get("YOUTUBE_API_KEY")
    if key and seleccion:
        try:
            fuentes["metadatos"] = f"YouTube Data API v3 ({enriquecer_api(seleccion, key)}/{len(seleccion)})"
        except Exception as e:  # noqa: BLE001
            log(f"[radar] YouTube Data API falló ({type(e).__name__}: {str(e)[:100]}) → yt-dlp")
            key = None
    if not key and seleccion:
        det = YtDlpDetalle()
        n = sum(1 for v in seleccion if det(v))
        fuentes["metadatos"] = (f"yt-dlp{'+cookies' if det.cookies else ''} ({n}/{len(seleccion)})" if n else
                                "solo búsqueda (YouTube pidió verificación anti-bot; configura YOUTUBE_API_KEY o YT_COOKIES)")
    for v in seleccion:
        puntuar(v)
    seleccion.sort(key=lambda v: v["score_viral"], reverse=True)

    # 4-5. transcripciones + textos clave
    out = Path(args.out) / ahora.strftime("%Y-%m-%d")
    (out / "transcripciones").mkdir(parents=True, exist_ok=True)
    tr = Transcriptor()
    if args.sin_transcripcion:
        tr.activo, tr.motivo = False, "desactivadas (--sin-transcripcion)"
    for v in seleccion:
        t = tr(v["id"])
        if t:
            (out / "transcripciones" / f"{v['id']}.txt").write_text(f"# {v['titulo']}\n# {v['url']}\n\n{t}\n",
                                                                    encoding="utf-8")
        v["transcripcion"] = {"disponible": bool(t), "palabras": len(t.split()) if t else 0,
                              "archivo": f"transcripciones/{v['id']}.txt" if t else None}
        v["textos_clave"] = textos_clave(v, t)
        v["adaptacion"] = adaptacion(v, v["textos_clave"])
    n_tr = sum(v["transcripcion"]["disponible"] for v in seleccion)
    fuentes["transcripciones"] = (f"youtube-transcript-api ({n_tr}/{len(seleccion)})" if tr.activo or n_tr else
                                  f"no disponibles ({tr.motivo}); textos clave desde descripción/extracto")

    campos = ["id", "url", "titulo", "canal", "pilar", "consulta", "publicado", "publicado_txt", "dias", "vistas",
              "vistas_dia", "likes", "comentarios", "engagement", "suscriptores", "ratio_vistas_suscriptores",
              "duracion_s", "cc", "relevancia", "claves_nicho", "temas", "score_viral", "fuente_metadatos", "tags",
              "extracto", "descripcion", "transcripcion", "textos_clave", "adaptacion"]
    resultado = {
        "generado": ahora.isoformat(timespec="seconds"),
        "semana": f"{ahora:%G-W%V}",
        "canal": "Dev Al Grano",
        "parametros": {k: v for k, v in vars(args).items() if k != "out"},
        "consultas": [c for c, _ in consultas],
        "fuentes": fuentes,
        "estadisticas": {"unicos": len(vistos), "en_nicho": len(candidatos), "seleccionados": len(seleccion),
                         "busquedas_fallidas": fallos, "descartes": descartes,
                         "por_pilar": {p: sum(1 for v in seleccion if v["pilar"] == p) for p in PILARES}},
        "temas_calientes": calientes[:10],
        "candidatos": [{k: v.get(k) for k in campos} for v in seleccion],
    }
    (out / "radar.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.copyfile(out / "radar.json", Path(args.out) / "latest.json")
    (out / "RADAR.md").write_text(markdown(resultado), encoding="utf-8")
    print(f"[ok] {len(seleccion)} candidatos -> {out}")
    for k, v in fuentes.items():
        print(f"     {k}: {v}")
    return 0 if seleccion else 1


def markdown(r: dict) -> str:
    md = [f"# Radar viral Dev Al Grano — semana {r['semana']}", "",
          f"Generado {r['generado']} · últimos {r['parametros']['dias']} días · inglés · "
          f"≥{r['parametros']['min_vistas']:,} vistas", "",
          "Fuentes: " + " · ".join(f"**{k}**: {v}" for k, v in r["fuentes"].items()), "",
          "**Temas calientes** (mismo producto en ≥3 canales): " + (" · ".join(
              f"`{t['tema']}` ({t['videos']} vídeos, {t['vistas']:,} vistas)" for t in r["temas_calientes"][:6]) or "—"), "",
          "| # | Score | Vistas | Vistas/día | Publicado | Dur. | Pilar | Vídeo | Canal |",
          "|---|---|---|---|---|---|---|---|---|"]
    for i, v in enumerate(r["candidatos"], 1):
        t = (v["titulo"] or "").replace("|", "/")
        md.append(f"| {i} | {v['score_viral']:,.0f} | {v['vistas']:,} | {v['vistas_dia']:,} | "
                  f"{v['publicado_txt'] or v['publicado'] or '—'} | {v['duracion_s'] // 60}:{v['duracion_s'] % 60:02d} | "
                  f"{v['pilar']} | [{t}]({v['url']}) | {v['canal']} |")
    for i, v in enumerate(r["candidatos"], 1):
        tc, ad = v["textos_clave"], v["adaptacion"]
        md += ["", f"## {i}. {v['titulo']}", f"{v['url']} · {v['canal']} · textos desde: {tc['fuente']}", "",
               f"- **Formato sugerido:** {ad['formato_sugerido']} · **Ángulo:** {ad['angulo_dev_al_grano']}",
               f"- **Herramientas:** {', '.join(tc['herramientas']) or '—'}",
               f"- **Gancho original:** {tc['gancho_original']}"]
        md += [f"- **Clave:** {f}" for f in tc["frases_clave"][:5]]
        if tc["capitulos"]:
            md.append("- **Capítulos:** " + " · ".join(c["titulo"] for c in tc["capitulos"][:8]))
    return "\n".join(md) + "\n"


if __name__ == "__main__":
    sys.exit(main())
