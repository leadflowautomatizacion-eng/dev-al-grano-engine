"""Motor de voz: Qwen3-TTS (licencia Apache 2.0). Clona y diseña voces sin GPU. Descargado una vez, no necesita conexión."""
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
import numpy as np
import torch

BASE, DISENO = "Qwen/Qwen3-TTS-12Hz-{}-Base", "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
IDIOMAS = {"es": "Spanish", "en": "English", "pt": "Portuguese", "fr": "French", "it": "Italian", "de": "German"}
CTX = 25                                                     # fotogramas de contexto al pasar de códigos a sonido (2 s)


def baja(repo: str) -> str:
    from huggingface_hub import snapshot_download
    try:
        d = snapshot_download(repo, local_files_only=True)
        if (Path(d) / "speech_tokenizer/preprocessor_config.json").exists() and (Path(d) / "model.safetensors").exists():
            return d
    except Exception:
        pass
    return snapshot_download(repo, max_workers=2)


class Motor:
    def __init__(self, tam: str = "0.6B", hilos: int = 4, diseno: bool = False):
        torch.set_num_threads(hilos)
        from qwen_tts import Qwen3TTSModel
        gpu = torch.cuda.is_available()
        self.m = Qwen3TTSModel.from_pretrained(baja(DISENO if diseno else BASE.format(tam)), device_map="cuda" if gpu else "cpu",
                                               dtype=torch.bfloat16 if gpu else torch.float32, attn_implementation="sdpa")
        self.sr, self.voces = 24000, {}

    def voz(self, wav: str, texto: str):
        """Huella de la voz: se calcula una vez y vale para todas las frases."""
        if wav not in self.voces:
            self.voces[wav] = self.m.create_voice_clone_prompt(ref_audio=wav, ref_text=texto)[0]
        return self.voces[wav]

    @torch.no_grad()
    def di(self, textos: list[str], voces: list, idi: str, semilla: int, temp: float = .8) -> list[np.ndarray]:
        """Todas las frases a la vez: en un procesador normal, doce cuestan poco más que una."""
        torch.manual_seed(semilla)
        m = self.m
        tope = int(max(len(t) for t in textos) / 9 * 12.5) + 25
        k = m._merge_generate_kwargs(max_new_tokens=tope, temperature=temp, subtalker_temperature=temp)
        cod, _ = m.model.generate(input_ids=m._tokenize_texts([m._build_assistant_text(t) for t in textos]),
                                  ref_ids=[m._tokenize_texts([m._build_ref_text(v.ref_text)])[0] for v in voces],
                                  voice_clone_prompt=m._prompt_items_to_voice_clone_prompt(voces), languages=[IDIOMAS[idi]] * len(textos), non_streaming_mode=False, **k)
        sal = []
        for c, v in zip(cod, voces):                         # solo el final de la referencia como contexto, no entera
            if len(c) < 3:
                sal.append(np.zeros(self.sr // 2, np.float32))
                continue
            ctx = v.ref_code[-CTX:].to(c.device)
            w, _ = m.model.speech_tokenizer.decode([{"audio_codes": torch.cat([ctx, c])}])
            sal.append(np.asarray(w[0][round(len(ctx) / (len(ctx) + len(c)) * len(w[0])):], np.float32))
        return sal

    def crea(self, texto: str, descripcion: str, idi: str, semilla: int) -> np.ndarray:
        torch.manual_seed(semilla)
        return self.m.generate_voice_design(text=texto, language=IDIOMAS[idi], instruct=descripcion)[0][0]

    def parecido(self, a: np.ndarray, v) -> float:
        e = self.m.model.extract_speaker_embedding(audio=a, sr=self.sr).flatten().float()
        return float(torch.cosine_similarity(e, v.ref_spk_embedding.flatten().float(), dim=0))
