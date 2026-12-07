#!/usr/bin/env python3
"""Dev Al Grano — radar viral: vídeos recientes en inglés + transcripciones limpias.

Busca en YouTube (yt-dlp, sin API key) vídeos recientes de los 4 pilares del canal, filtra por
fecha/idioma/visitas, calcula un score viral (visitas/día + engagement) y descarga la
transcripción en inglés (youtube-transcript-api), limpia y lista para adaptar a guion.

Uso:
  python radar_viral.py                                   # consultas por defecto, últimos 7 días
  python radar_viral.py --dias 3 --por-consulta 15 --top 10
  python radar_viral.py -q "ollama tutorial" -q "open source alternative to notion"
En IPs de nube (GitHub Actions, contenedores) YouTube puede bloquear detalle/transcripciones:
  YT_COOKIES=cookies.txt  (formato Netscape) para yt-dlp · YT_PROXY=http://user:pass@host:port para transcripciones.
  Sin ellos, el radar sigue funcionando con los metadatos de la búsqueda.
Salida: radar/<fecha>/radar.json, radar/<fecha>/RADAR.md, radar/<fecha>/transcripciones/<id>.txt
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

CONSULTAS = [
    # 1. Alternativas Open Source
    "open source alternative to", "self-hosted alternative", "replace paid software open source",
    # 2. IA en local
    "run llm locally", "ollama", "local ai no api", "local ai agent", "llama.cpp",
    # 3. Dev / CLI
    "cli tools developers", "terminal productivity", "github copilot alternative free",
    # 4. Sin humo
    "benchmark local llm gpu vram", "honest review developer tool",
]

RUIDO = re.compile(r"\[(?:music|applause|laughter|inaudible|__|[^\]]{0,20})\]|\((?:music|applause|laughs?)\)|♪+|>>", re.I)
MULETILLAS = re.compile(r"\b(?:um+|uh+|erm|you know,|i mean,)\s*", re.I)


def _opts(**extra) -> dict:
    """Opciones yt-dlp. YT_COOKIES=/ruta/cookies.txt evita el bloqueo «not a bot» en IPs de nube."""
    o = {"quiet": True, "no_warnings": True, "skip_download": True, **extra}
    if os.environ.get("YT_COOKIES") and Path(os.environ["YT_COOKIES"]).is_file():
        o["cookiefile"] = os.environ["YT_COOKIES"]
    return o


def filtro_fecha(dias: int) -> str:
    """Parámetro sp de YouTube: filtro de fecha de subida (hoy / semana / mes / año)."""
    if dias <= 1:
        return "EgIIAg%253D%253D"
    if dias <= 7:
        return "EgIIAw%253D%253D"
    if dias <= 31:
        return "EgIIBA%253D%253D"
    return "EgIIBQ%253D%253D"


def buscar(consulta: str, n: int, dias: int = 7) -> list[dict]:
    import yt_dlp
    from urllib.parse import quote_plus
    opts = _opts(extract_flat="in_playlist", playlistend=n)
    # "ytsearchdate" ya no existe en yt-dlp: URL de resultados con filtro de fecha de subida
    url = f"https://www.youtube.com/results?search_query={quote_plus(consulta)}&sp={filtro_fecha(dias)}"
    with yt_dlp.YoutubeDL(opts) as ydl:
        res = ydl.extract_info(url, download=False)
    return [e for e in (res or {}).get("entries", []) if e and e.get("id")]


def detalle(video_id: str) -> dict | None:
    import yt_dlp
    opts = _opts()
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            return ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
    except Exception as e:  # noqa: BLE001
        print(f"  · {video_id}: sin detalle ({str(e)[:80]})", file=sys.stderr)
        return None


def es_ingles(info: dict) -> bool:
    lang = (info.get("language") or "").lower()
    if lang:
        return lang.startswith("en")
    subs = {**(info.get("subtitles") or {}), **(info.get("automatic_captions") or {})}
    if any(k.startswith("en") for k in (info.get("subtitles") or {})):
        return True
    texto = f"{info.get('title') or ''} {(info.get('description') or '')[:300]}"
    ascii_ratio = sum(c.isascii() for c in texto) / max(1, len(texto))
    con_subs = bool(subs) or "automatic_captions" not in info    # metadatos parciales: no se sabe
    return ascii_ratio > 0.97 and con_subs and bool(re.search(r"\b(the|and|how|you|with|to)\b", texto, re.I))


def transcripcion(video_id: str) -> str | None:
    """Compatible con youtube-transcript-api 1.x (instancia) y 0.6.x (estático)."""
    from youtube_transcript_api import YouTubeTranscriptApi
    try:
        try:
            proxy = os.environ.get("YT_PROXY")                 # p. ej. http://user:pass@host:port
            if proxy:
                from youtube_transcript_api.proxies import GenericProxyConfig
                api = YouTubeTranscriptApi(proxy_config=GenericProxyConfig(http_url=proxy, https_url=proxy))
            else:
                api = YouTubeTranscriptApi()
            partes = [s.text for s in api.fetch(video_id, languages=["en", "en-US", "en-GB"])]
        except AttributeError:
            partes = [s["text"] for s in YouTubeTranscriptApi.get_transcript(video_id, languages=["en", "en-US", "en-GB"])]
    except Exception as e:  # noqa: BLE001
        print(f"  · {video_id}: sin transcripción ({type(e).__name__})", file=sys.stderr)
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
    texto = re.sub(r"\b(\w+)( \1\b)+", r"\1", texto, flags=re.I)   # "the the" -> "the"
    texto = re.sub(r"\s+([,.!?])", r"\1", texto)
    # párrafos de ~5 frases para lectura rápida
    frases = re.split(r"(?<=[.!?])\s+", texto)
    return "\n\n".join(" ".join(frases[i:i + 5]) for i in range(0, len(frases), 5)).strip()


def score(info: dict, ahora: datetime) -> tuple[float, float]:
    ts = info.get("timestamp") or info.get("release_timestamp")
    if not ts and not info.get("upload_date"):
        return round((info.get("view_count") or 0) / 3.5, 1), None   # fecha desconocida: ~mitad de semana
    if ts:
        pub = datetime.fromtimestamp(ts, timezone.utc)
    else:
        pub = datetime.strptime(info.get("upload_date", ahora.strftime("%Y%m%d")), "%Y%m%d").replace(tzinfo=timezone.utc)
    dias = max(0.25, (ahora - pub).total_seconds() / 86400)
    vistas = info.get("view_count") or 0
    eng = ((info.get("like_count") or 0) + 3 * (info.get("comment_count") or 0)) / max(1, vistas)
    subs = info.get("channel_follower_count") or 0
    outlier = vistas / max(1000, subs)                        # vistas por encima del tamaño del canal
    return round(vistas / dias * (1 + 10 * eng) * (1 + min(outlier, 5)), 1), round(dias, 1)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-q", "--consulta", action="append", help="consulta (repetible); por defecto, las de los 4 pilares")
    ap.add_argument("--dias", type=int, default=7)
    ap.add_argument("--por-consulta", type=int, default=12)
    ap.add_argument("--min-vistas", type=int, default=5000)
    ap.add_argument("--min-dur", type=int, default=60, help="segundos (descarta Shorts por defecto; 0 para incluir)")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--out", default="radar")
    args = ap.parse_args()

    ahora = datetime.now(timezone.utc)
    limite = ahora - timedelta(days=args.dias)
    consultas = args.consulta or CONSULTAS
    candidatos: dict[str, str] = {}
    for c in consultas:
        try:
            for e in buscar(c, args.por_consulta, args.dias):
                candidatos.setdefault(e["id"], (c, e))
        except Exception as e:  # noqa: BLE001
            print(f"[radar] búsqueda '{c}' falló: {e}", file=sys.stderr)
    print(f"[radar] {len(candidatos)} candidatos de {len(consultas)} consultas")

    videos = []
    for vid, (consulta, plano) in candidatos.items():
        info = detalle(vid)
        parcial = info is None
        if parcial:                                       # bloqueo anti-bot: metadatos de la búsqueda
            info = {**plano, "upload_date": None}
        if info.get("live_status") in ("is_live", "is_upcoming"):
            continue
        up = info.get("upload_date")
        if up and datetime.strptime(up, "%Y%m%d").replace(tzinfo=timezone.utc) < limite - timedelta(days=1):
            continue
        if (info.get("view_count") or 0) < args.min_vistas or (info.get("duration") or 0) < args.min_dur:
            continue
        if not es_ingles(info):
            continue
        s, dias = score(info, ahora)
        videos.append({
            "id": vid, "url": f"https://www.youtube.com/watch?v={vid}", "titulo": info.get("title"),
            "canal": info.get("channel") or info.get("uploader"), "suscriptores": info.get("channel_follower_count"),
            "publicado": up, "dias": dias, "vistas": info.get("view_count"), "likes": info.get("like_count"),
            "comentarios": info.get("comment_count"), "duracion_s": info.get("duration"),
            "score_viral": s, "consulta": consulta, "tags": (info.get("tags") or [])[:12],
            "metadatos": "parciales (búsqueda)" if parcial else "completos",
        })
    videos.sort(key=lambda v: v["score_viral"], reverse=True)
    videos = videos[: args.top]

    out = Path(args.out) / ahora.strftime("%Y-%m-%d")
    (out / "transcripciones").mkdir(parents=True, exist_ok=True)
    for v in videos:
        t = transcripcion(v["id"])
        v["transcripcion"] = f"transcripciones/{v['id']}.txt" if t else None
        v["palabras"] = len(t.split()) if t else 0
        if t:
            (out / "transcripciones" / f"{v['id']}.txt").write_text(f"# {v['titulo']}\n# {v['url']}\n\n{t}\n", encoding="utf-8")

    (out / "radar.json").write_text(json.dumps({"generado": ahora.isoformat(), "dias": args.dias,
                                                "consultas": consultas, "videos": videos},
                                               ensure_ascii=False, indent=1), encoding="utf-8")
    md = [f"# Radar viral Dev Al Grano — {ahora:%Y-%m-%d}", "",
          f"Últimos {args.dias} días · inglés · ≥{args.min_vistas} vistas", "",
          "| # | Score | Vistas | Días | Vídeo | Canal | Transcripción |", "|---|---|---|---|---|---|---|"]
    for i, v in enumerate(videos, 1):
        titulo = (v["titulo"] or "").replace("|", "/")
        tr = f"[{v['palabras']} palabras]({v['transcripcion']})" if v["transcripcion"] else "—"
        md.append(f"| {i} | {v['score_viral']:,.0f} | {v['vistas']:,} | {v['dias'] if v['dias'] is not None else '≤' + str(args.dias)} | [{titulo}]({v['url']}) | {v['canal']} | {tr} |")
    (out / "RADAR.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"[ok] {len(videos)} vídeos · {sum(1 for v in videos if v['transcripcion'])} transcripciones -> {out}")


if __name__ == "__main__":
    main()
