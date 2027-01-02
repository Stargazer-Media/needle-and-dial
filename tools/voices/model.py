# SPDX-License-Identifier: MPL-2.0
"""The voice models, pinned (audit D2). Kokoro's config, its weights and every voice come from Hugging Face at one
commit, through the kokoro release requirements/voices.txt pins, so a line recorded again in a year sounds like the
takes on the air. Each take records what made it (made): the model, its commit and the kokoro release. Kokoro speaks no
Dutch, so the Dutch station's announcer is another model's (Kitten, below), pinned the same way.

The commit is the one every take so far was recorded from: the model's main branch hasn't moved since 10 April 2025
(checked 3 December 2026), and the takes were recorded in November 2026 with kokoro 0.9.4, still its latest
release. To move to a newer model, change MODEL_REVISION and record again: takes made before keep their own made.
"""
MODEL_REPO = 'hexgrad/Kokoro-82M'
MODEL_REVISION = 'f3ff3571791e39611d31c381e3a41a3af07b4987'  # "Update README.md", 10 Apr 2025
MODEL_FILE = 'kokoro-v1_0.pth'


class Kokoro:
    """The pinned model, a pipeline for each language it's asked for, and the pinned voices' files. Building it
    downloads the config and the weights (once: Hugging Face's cache keeps them)."""

    def __init__(self):
        from importlib.metadata import version

        import torch
        from huggingface_hub import hf_hub_download
        from kokoro import KModel

        self._get = lambda name: hf_hub_download(repo_id=MODEL_REPO, filename=name, revision=MODEL_REVISION)
        device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.model = KModel(repo_id=MODEL_REPO, config=self._get('config.json'), model=self._get(MODEL_FILE)).to(device).eval()
        self.made = {'model': MODEL_REPO, 'revision': MODEL_REVISION, 'kokoro': version('kokoro')}
        self._pipes = {}

    def pipeline(self, lang):
        """The pipeline for a voice's language (its name's first letter: a American, b British)."""
        from kokoro import KPipeline

        if lang not in self._pipes:
            self._pipes[lang] = KPipeline(lang_code=lang, repo_id=MODEL_REPO, model=self.model)
        return self._pipes[lang]

    def voice(self, name):
        """A voice's file at the pinned commit, to give the pipeline in place of the voice's name (which it would
        fetch from the model's main branch). A voice the model doesn't have raises Hugging Face's own error."""
        path = self._get(f'voices/{name}.pt')
        assert path.endswith('.pt'), path  # how KPipeline knows a file from a name
        return path


# The Dutch station's announcer, Fenna (the owner's pick, by ear, 1 January 2027: "the noisiness fits the DIY nature of a
# pirate station", so nothing is done to her noise). The commit is the one the takes heard then were made from.
KITTEN_REPO = 'KittenML/kitten-tts-2-mini'
KITTEN_REVISION = '8e89ae2a718ee4bb893c67d67657e520e6112faf'  # 18 Nov 2026
KITTEN_LANGUAGE, KITTEN_END, KITTEN_MOST = {'d': 'nl'}, 10, 350  # a voice's language, by its name's first letter; the sound that ends a line; the most sounds read at once


class Kitten:
    """Kitten TTS 2 Mini (Apache 2.0), which reads sounds (dutch.py) as its own package has it read them (kittenml 0.9.9's
    KittenTTS2Tiny). The package stays out: it wants a phonemizer that can't be installed beside Kokoro's, and much else this
    needs none of. Its sounds and this one's are the same (checked on the eleven lines the owner heard her read)."""

    def __init__(self):
        import json
        from importlib.metadata import version

        from huggingface_hub import hf_hub_download

        self._get = lambda name: hf_hub_download(repo_id=KITTEN_REPO, filename=name, revision=KITTEN_REVISION)
        self.config, self._styles = json.loads(self._read('config.json')), {}
        self.vocab = json.loads(self._read(self.config['vocab']))
        self.made = {'model': KITTEN_REPO, 'revision': KITTEN_REVISION, 'onnxruntime': version('onnxruntime')}

    def _read(self, name):
        with open(self._get(name), encoding='utf-8') as f:
            return f.read()

    def voice(self, name):
        """A voice's language, as the model lists it, and its style for a line of each length: df_fenna is its Dutch "fenna"."""
        import numpy as np

        lang, key = self.config['languages'][KITTEN_LANGUAGE[name[0]]], name.split('_', 1)[1]
        if name not in self._styles:
            with np.load(self._get(lang['voices'])) as z:
                self._styles[name] = z[key].astype(np.float32)
        return lang, self._styles[name]

    def read(self, sounds, voice, seed, speed=1.0):
        """A line's sounds read aloud: 24,000 samples a second. The model adds a little noise to every reading, from a seed it's
        given as it's loaded, so it's loaded for each: the same line comes out the same, whatever was read before it."""
        import numpy as np
        import onnxruntime

        strange = sorted({c for c in sounds if c not in self.vocab})
        if strange or len(sounds) > KITTEN_MOST:
            raise ValueError(f'{sounds}: ' + (f'no such sounds as {" ".join(strange)}' if strange else f'{len(sounds)} sounds, and it reads {KITTEN_MOST} at once'))
        lang, styles = self.voice(voice)
        ids = [0, *(self.vocab[c] for c in sounds), KITTEN_END, 0]
        onnxruntime.set_seed(seed)
        x, frames = onnxruntime.InferenceSession(self._get(lang['model_file']), providers=['CPUExecutionProvider']).run(None, {
            'input_ids': np.array([ids], dtype=np.int64), 'style': styles[min(len(ids) - 1, len(styles) - 1)][None], 'speed': np.array([speed], dtype=np.float32)})
        x = np.clip(np.asarray(x, dtype=np.float32).reshape(-1), -1, 1)
        frame = max(1, round(len(x) / max(1, int(frames.sum()))))
        after = max(0, int(frames[-1]) - 1) * frame  # what the sound that ends the line lasts, past its first frame
        x = (x[:-after] if after and after + frame < len(x) else x).copy()
        fade = min(120, len(x) // 8)  # 5 ms, so it starts and stops without a click
        x[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
        x[len(x) - fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
        return x
