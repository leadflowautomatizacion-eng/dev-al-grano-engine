#!/usr/bin/env python3
"""Da a una voz acento de España y emociones, conservando el timbre. Se hace una vez por voz.
  python emociones.py NOMBRE --genero hombre|mujer [--idioma es] [--acento]
Usa Chatterbox (licencia MIT) en su propio entorno: ver requisitos_emociones.txt"""
import argparse
import itertools
import json
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
import librosa
import numpy as np
import soundfile as sf
import torch

from texto import hablar
from voz import VOCES, errores, escucha, guarda, oido, recorta

AQUI = Path(__file__).parent
TEXTOS = json.loads((AQUI / "actores/textos.json").read_text())
EMO = ("triste", "alegre", "enfadado", "misterio", "epico")
FUERZA = {"fuerte": .85, "suave": .4}
ES, B, FON = "ResembleAI/Chatterbox-Multilingual-es-es", "ResembleAI/chatterbox", "facebook/wav2vec2-lv-60-espeak-cv-ft"


def baja(repo, *p):
    from huggingface_hub import snapshot_download
    try:
        d = Path(snapshot_download(repo, allow_patterns=list(p), local_files_only=True))
        if all(list(d.glob(x)) for x in p):
            return d
    except Exception:
        pass
    return Path(snapshot_download(repo, allow_patterns=list(p), max_workers=2))


def carga(idi: str):
    from chatterbox import mtl_tts as M
    from safetensors.torch import load_file
    d = baja(ES, "s3gen_v3.safetensors", "grapheme_mtl_merged_expanded_v1.json")
    pesos = baja(ES, "t3_es_es.safetensors") / "t3_es_es.safetensors" if idi == "es" else baja(B, "t3_mtl23ls_v3.safetensors") / "t3_mtl23ls_v3.safetensors"
    ve = M.VoiceEncoder()
    ve.load_state_dict(torch.load(baja(B, "ve.pt") / "ve.pt", map_location="cpu", weights_only=True))
    s = load_file(pesos)
    cfg = M.T3Config.multilingual()
    cfg.text_tokens_dict_size = s["text_emb.weight"].shape[0]
    t3, g = M.T3(cfg), M.S3Gen()
    t3.load_state_dict(s)
    g.load_state_dict(load_file(d / "s3gen_v3.safetensors"), strict=False)
    return M.ChatterboxMultilingualTTS(t3.eval(), g.eval(), ve.eval(), M.MTLTokenizer(str(d / "grapheme_mtl_merged_expanded_v1.json")), "cpu")


class Zetas:
    """Cuenta las zetas que suenan de verdad: así se sabe si la voz sesea."""
    def __init__(self):
        from transformers import Wav2Vec2ForCTC
        d = baja(FON, "config.json", "vocab.json", "pytorch_model.bin")
        self.m, v = Wav2Vec2ForCTC.from_pretrained(d).eval(), json.loads((d / "vocab.json").read_text())
        self.z = v["θ"]

    @torch.no_grad()
    def __call__(self, a, sr, texto) -> float:
        x = librosa.resample(a, orig_sr=sr, target_sr=16000)
        r = self.m(torch.tensor((x - x.mean()) / x.std())[None]).logits[0].argmax(-1).tolist()
        t = hablar(texto).lower()
        hay = sum(t.count(c) for c in ("z", "ce", "ci", "cé", "cí"))
        return min(1, sum(k == self.z for k, _ in itertools.groupby(r)) / max(1, hay))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("nombre"), p.add_argument("--genero", required=True, choices=("hombre", "mujer")), p.add_argument("--idioma", default="es", choices=("es", "en"))
    p.add_argument("--acento", action="store_true", help="rehace también la voz normal con acento de España (no lo uses con tu propia voz)")
    p.add_argument("--solo", nargs="*", choices=EMO, help="solo estas emociones; vacío, ninguna"), p.add_argument("--tomas", type=int, default=3)
    a = p.parse_args()
    d = VOCES / a.nombre
    ficha = json.loads((d / "ficha.json").read_text())
    torch.set_num_threads(4)
    m, w, z = carga(a.idioma), oido(), Zetas() if a.idioma == "es" else None
    huella = lambda x, sr: (lambda v: v / np.linalg.norm(v))(m.ve.embeds_from_wavs([librosa.resample(x, orig_sr=sr, target_sr=16000)], sample_rate=16000).mean(0))  # noqa: E731
    timbre = d / "timbre.wav"                                 # el original manda siempre en el timbre
    if not timbre.exists():
        timbre.write_bytes((d / "normal.wav").read_bytes())
    x0, sr0 = sf.read(timbre, dtype="float32")
    R = huella(x0, sr0)
    m.prepare_conditionals(str(timbre))
    gen = m.conds.gen

    def toma(nombre, actor, fuerza, medio=False, tope=9.):
        """Ritmo y emoción del actor, acento del modelo, timbre de la voz."""
        t, mejor = TEXTOS[a.idioma][nombre.split("_")[0]], None
        m.prepare_conditionals(str(actor), exaggeration=fuerza)
        if medio:                                            # suave: mitad voz normal, mitad actor
            e = m.conds.t3.cond_prompt_speech_tokens
            m.prepare_conditionals(str(d / "normal.wav"), exaggeration=fuerza)
            n = m.conds.t3.cond_prompt_speech_tokens
            k = min(e.shape[1], n.shape[1]) // 2
            m.conds.t3.cond_prompt_speech_tokens = torch.cat([n[:, :k], e[:, -k:]], 1)
        m.conds.gen = gen
        for s in range(a.tomas):
            torch.manual_seed(100 * s + 2)
            x = recorta(m.generate(t, a.idioma, exaggeration=fuerza, temperature=.7)[0].numpy(), m.sr)
            e, _ = errores(hablar(t, a.idioma), " ".join(q[0] for q in escucha(w, x, m.sr, a.idioma)), a.idioma)
            par, zz = float(huella(x, m.sr) @ R), z(x, m.sr, t) if z else 1
            nota = e * .04 + max(0, .93 - par) * 3 + (1 - zz) * .5
            print(f"[{nombre}] toma {s + 1}: {len(x) / m.sr:.1f} s · {e} letras mal · parecido {par:.2f} · zetas {zz:.0%}", flush=True)
            if mejor is None or nota < mejor[0]:
                mejor = (nota, x, e)
            if nota < .15:
                break
        if mejor[2] > 4:
            print(f"[{nombre}] descartada: ninguna toma dice bien el texto")
            return 1
        if mejor[0] < tope:
            guarda(a.nombre, nombre, mejor[1], m.sr, hablar(t, a.idioma), ficha["origen"])
        return mejor[0]

    if a.acento:
        n = toma("normal", timbre, .5)
        for _ in range(2):                                   # con su propia mejor toma como modelo, el acento se afianza
            if n > .15:
                n = min(n, toma("normal", d / "normal.wav", .5, tope=n))
    for e in EMO if a.solo is None else a.solo:
        actor = AQUI / "actores" / a.genero / f"{e}.flac"
        toma(e, actor, FUERZA["fuerte"])
        toma(f"{e}_suave", actor, FUERZA["suave"], medio=True)
    print("Listas:", ", ".join(sorted(x.stem for x in d.glob("*.wav") if x.stem != "timbre")))


if __name__ == "__main__":
    sys.exit(main())
