# SPDX-License-Identifier: MPL-2.0
"""The voice model is pinned (audit D2): python3 tools/test_voice_model.py

tools/voices/model.py gets Kokoro's config, weights and voices from one commit on Hugging Face, and says what made a
take: the model, that commit and the kokoro release. Offline: Hugging Face, kokoro and torch are stood in for, so this
checks the wiring, not the voices. Also: nothing else in tools/voices builds a pipeline or fetches from the model's
main branch; kokoro is pinned in requirements/voices.in and .txt; every take on the air says what made it; and
approve.py keeps that when it puts takes on the air. The Dutch station's model (Kitten) is checked the same way, its sound
made by a stand-in too, and so is how a Dutch line's sounds are put together (dutch.py), from a stand-in for its guesser.
"""
import importlib.metadata
import json
import os
import pathlib
import re
import sys
import tempfile
import types

try:
    import numpy as np
except ImportError:
    np = None

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools' / 'voices'))
fails = []


def check(cond, what):
    if not cond:
        fails.append(what)
        print('FAIL', what)


# Stand-ins: hf_hub_download notes what it was asked for and answers with a path in the cache.
asked = []


def hf_hub_download(repo_id, filename, revision=None, **kw):
    asked.append((repo_id, filename, revision))
    return f'/cache/{repo_id}/snapshots/{revision or "main"}/{filename}'


class KModel:
    def __init__(self, repo_id=None, config=None, model=None, disable_complex=False):
        self.repo_id, self.config, self.weights, self.device = repo_id, config, model, None

    def to(self, device):
        self.device = device
        return self

    def eval(self):
        return self


class KPipeline:
    def __init__(self, lang_code, repo_id=None, model=True, **kw):
        self.lang_code, self.repo_id, self.model = lang_code, repo_id, model


hub = types.ModuleType('huggingface_hub')
hub.hf_hub_download = hf_hub_download
kokoro = types.ModuleType('kokoro')
kokoro.KModel, kokoro.KPipeline = KModel, KPipeline
torch = types.ModuleType('torch')
torch.cuda = types.SimpleNamespace(is_available=lambda: False)
sys.modules.update({'huggingface_hub': hub, 'kokoro': kokoro, 'torch': torch})
real_version = importlib.metadata.version
importlib.metadata.version = lambda name: '0.9.4' if name == 'kokoro' else real_version(name)

import model  # noqa: E402

check(re.fullmatch(r'[0-9a-f]{40}', model.MODEL_REVISION), f'the revision is a full commit hash: {model.MODEL_REVISION}')
k = model.Kokoro()
a, b, a2 = k.pipeline('a'), k.pipeline('b'), k.pipeline('a')
voice = k.voice('am_adam')
check(asked and all(r == model.MODEL_REPO and rev == model.MODEL_REVISION for r, _, rev in asked), f'everything fetched at the pinned commit: {asked}')
check(sorted(f for _, f, _ in asked) == sorted(['config.json', model.MODEL_FILE, 'voices/am_adam.pt']), f'what was fetched: {asked}')
check(k.model.config.endswith('/config.json') and k.model.weights.endswith('/' + model.MODEL_FILE) and model.MODEL_REVISION in k.model.weights, 'the model built from the pinned files')
check(k.model.device == 'cpu', 'on the CPU when there is no GPU')
check(a is a2 and a is not b and a.model is k.model and b.model is k.model and a.repo_id == model.MODEL_REPO, 'one pipeline a language, all on the one pinned model')
check(voice.endswith('/voices/am_adam.pt') and model.MODEL_REVISION in voice, f'a voice is its file at the pinned commit: {voice}')
check(k.made == {'model': model.MODEL_REPO, 'revision': model.MODEL_REVISION, 'kokoro': '0.9.4'}, f'what a take records: {k.made}')

# The Dutch station's model: a config, a list of sounds, voices and an ONNX graph, whose stand-in gives a second for each sound.
if np is None:
    check(os.environ.get('GITHUB_EVENT_NAME') != 'pull_request', 'no numpy here (requirements/review.txt), so the Dutch model goes unchecked')
else:
    with tempfile.TemporaryDirectory() as tmp:
        np.savez(f'{tmp}/voices_nl.npz', fenna=np.zeros((6, 4)), sanne=np.ones((6, 4)))
        given = {'config.json': json.dumps({'vocab': 'vocab.json', 'languages': {'nl': {'model_file': 'mini.onnx', 'voices': 'voices_nl.npz'}}}), 'vocab.json': json.dumps({c: n for n, c in enumerate('ˈˌ.aɪnvɑ ', 20)})}
        for name, text in given.items():
            pathlib.Path(tmp, name).write_text(text, encoding='utf-8')
        ran = []

        class InferenceSession:
            def __init__(self, path, providers=None):
                self.path = path

            def run(self, _, x):
                ran.append((self.path, dict(x), seeds[-1]))
                frames = np.ones(x['input_ids'].shape[1], dtype=np.int64)
                frames[-1] = 4  # the sound that ends a line lasts, and all but a frame of it is cut
                return np.full(int(frames.sum()) * 100, 2.0, dtype=np.float32), frames

        seeds, onnx = [], types.ModuleType('onnxruntime')
        onnx.set_seed, onnx.InferenceSession = seeds.append, InferenceSession
        sys.modules['onnxruntime'] = onnx
        hub.hf_hub_download = lambda repo_id, filename, revision=None: (asked.append((repo_id, filename, revision)), f'{tmp}/{filename}')[1]
        importlib.metadata.version = lambda name: {'onnxruntime': '1.32.0'}.get(name) or real_version(name)
        asked.clear()
        d = model.Kitten()
        x = d.read('vɑn.', 'df_fenna', 7)
        check(re.fullmatch(r'[0-9a-f]{40}', model.KITTEN_REVISION) and {(r, rev) for r, _, rev in asked} == {(model.KITTEN_REPO, model.KITTEN_REVISION)}, f'the Dutch model fetched at its pinned commit: {asked}')
        check(sorted(f for _, f, _ in asked) == ['config.json', 'mini.onnx', 'vocab.json', 'voices_nl.npz'], f'and nothing else of it: {asked}')
        check(d.made == {'model': model.KITTEN_REPO, 'revision': model.KITTEN_REVISION, 'onnxruntime': '1.32.0'}, f'what a Dutch take records: {d.made}')
        check(ran[0][1]['input_ids'].tolist() == [[0, 26, 27, 25, 22, model.KITTEN_END, 0]] and not ran[0][1]['style'].any() and ran[0][2] == 7, f'its sounds between its marks, in the voice asked for, from the seed: {ran[0]}')
        check(len(x) == 700 and x.max() == 1 and x[0] == x[-1] == 0, f'cut a frame past its last sound, inside full scale, without a click at either end: {len(x)} samples')
        for wrong in ('vɑn?', 'a' * (model.KITTEN_MOST + 1)):
            try:
                check(d.read(wrong, 'df_fenna', 7) is None, f'a line with a sound it has no number for, or too many, is an error: {wrong[:9]}')
            except ValueError:
                pass

import dutch  # noqa: E402

GUESS = {'Van Radio Veronica, aan boord van de Norderney,': 'vɑn rˈaːdiˌoː vərɔnˈikaː, aːn bˈɔːrt vɑn də nˈɔrdərnˌeːi,', 'Veronica': 'vərɔnˈikaː', 'Norderney': 'nˈɔrdərnˌeːi', 'boord': 'bˈɔːr'}
dutch.ear = lambda: GUESS.__getitem__
marked = 'Van Radio [Veronica](/veːrˈoːnikaː/), aan boord van de [Norderney](/nˌɔrdərnˈɛɪ/),'
check(dutch.sounds(marked) == 'vɑn rˈaːdiˌoː veːrˈoːnikaː, aːn bˈɔːrt vɑn də nˌɔrdərnˈɛɪ,', f'a marked word is said with its own sounds, and the rest as guessed: {dutch.sounds(marked)}')
try:
    check(dutch.sounds('Van Radio Veronica, aan [boord](/bˈoːrt/) van de Norderney,') is None, "a marked word whose guess isn't in the line's sounds is an error")
except ValueError:
    pass
years = {1961: 'negentieneenenzestig', 1972: 'negentientweeënzeventig', 1980: 'negentientachtig', 1999: 'negentiennegenennegentig', 2000: 'tweeduizend', 2003: 'tweeduizend drie', 2014: 'tweeduizend veertien', 2021: 'tweeduizend eenentwintig'}
check({y: dutch.year(y) for y in years} == years, f'years in words: { {y: dutch.year(y) for y in years} }')
check(dutch.said(1979)[1] == 'nˌeːɣəntinˌeːɣənənsˈeːvəntəx', f"and in sounds, the seventy's stress the strongest: {dutch.said(1979)[1]}")
import package  # noqa: E402

line = package.say('zoals uitgezonden in tweeduizend tweeëntwintig.', '1562', package.prons({'voice': 'df_fenna'}), 'd')
check(line == f"zoals uitgezonden in [tweeduizend tweeëntwintig](/{dutch.said(2022)[1]}/).", f'a year in a Dutch line is marked whole: {line}')

# Nothing else builds a pipeline, or fetches from the model's main branch.
for f in sorted((ROOT / 'tools' / 'voices').glob('*.py')):
    src = f.read_text(encoding='utf-8')
    if f.name != 'model.py':
        check('KPipeline(' not in src and 'KModel(' not in src and 'InferenceSession(' not in src, f'{f.name} builds its own pipeline or model')
    for m in re.finditer(r'hf_hub_download\(([^)]*)\)', src):
        check('revision=' in m.group(1) or f.name == 'model.py', f'{f.name} fetches from Hugging Face without the revision: {m.group(0)}')

# kokoro pinned where the lock is made and in the lock.
ins = (ROOT / 'requirements' / 'voices.in').read_text(encoding='utf-8')
txt = (ROOT / 'requirements' / 'voices.txt').read_text(encoding='utf-8')
check(re.search(r'^kokoro==0\.9\.4\b', ins, re.M) and re.search(r'^kokoro==0\.9\.4\b', txt, re.M), 'kokoro 0.9.4 in requirements/voices.in and .txt')
check(re.search(r'^onnxruntime\b', ins, re.M) and re.search(r'^onnxruntime==', txt, re.M), "onnxruntime, which runs the Dutch station's model, in requirements/voices.in and .txt")

# Every take on the air says what made it, and approve.py keeps it.
man = json.loads((ROOT / 'audio' / 'announcements' / 'manifest.json').read_text(encoding='utf-8'))
clips = [c for st in man['stations'] for c in st['clips']]
check(clips and all(c.get('made', {}).get('revision') and c['made'].get('model') and (c['made'].get('kokoro') or c['made'].get('onnxruntime')) for c in clips),
      'a take on the air without its made: ' + ', '.join(c['file'] for c in clips if not c.get('made'))[:200])
check("'made'" in (ROOT / 'tools' / 'voices' / 'approve.py').read_text(encoding='utf-8'), 'approve.py keeps made')

print(f'{len(fails)} failures' if fails else f'voice model: all checks passed ({len(clips)} takes on the air, each with what made it)')
sys.exit(1 if fails else 0)
