#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""A Dutch voice audition: free models that speak Dutch read the same lines (lines.json), on GitHub's runners, which
can reach Hugging Face. One MP3 a line, and a manifest that names the model, its commit and how long it took.

  python3 render.py OUT mini [int8|fp32]     Kitten TTS 2 Mini's Dutch voices
  python3 render.py OUT kitten2              Kitten TTS 2's Dutch voices
  python3 render.py OUT voxcpm2 KEY          a voice VoxCPM2 makes from a description (DESIGNS), two tries of it
"""
import json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
LINES = json.load(open(os.path.join(HERE, 'lines.json'), encoding='utf-8'))['lines']
DESIGNS = {
    'vrouw-warm': 'A Dutch woman in her early thirties from Amsterdam, warm and clear voice, calm, confident and friendly, professional radio announcer, native Netherlands Dutch accent',
    'vrouw-droog': 'A Dutch woman in her forties, low and slightly dry voice, amused, unhurried, late-night radio announcer, native Netherlands Dutch accent',
    'man-dj': 'A Dutch man in his late twenties, bright, energetic and friendly voice, lively pace, nineteen-seventies pop radio disc jockey, native Netherlands Dutch accent',
    'man-diep': 'A Dutch man in his fifties, deep resonant voice, calm and clear, classic radio announcer, native Netherlands Dutch accent',
}
# Names the sounds' guesser (espeak-ng) gets wrong in Dutch, put right in the model's own sounds, as scripts.txt's "pron:"
# lines do for Kokoro: the ro of Veronica and the nique of Monique carry the stress, Amigo has a hard g, and so on.
PRON = {'vərɔnˈikaː': 'veːrˈoːnikaː', 'aːmˈiɣoː': 'aːmˈiɡoː', 'mˈoːnik': 'moːnˈik', 'rˈɔss rˈeːvɛŋə': 'rˈɔs rivˈɛnʃ', 'rˈɔs rˈeːvɛŋə': 'rˈɔs rivˈɛnʃ',
        'nˈɔrdərnˌeːi': 'nˌɔrdərnˈɛɪ'}
# What a designed voice says first, for the rest of its lines to copy: a description gives a new voice each time.
FIRST = 'Goedenavond, dames en heren. Hier is de radio, met muziek uit de jaren zestig en zeventig, de hele nacht door.'


def log(*a):
    print(*a, flush=True)


def save(out, voice, lid, x, sr):
    import numpy as np
    import soundfile as sf
    d = os.path.join(out, voice)
    os.makedirs(d, exist_ok=True)
    x = np.asarray(x, dtype=np.float32).reshape(-1)
    sf.write(os.path.join(d, lid + '.mp3'), np.clip(x, -1, 1), sr, format='MP3', subtype='MPEG_LAYER_III', compression_level=0.1)
    return len(x) / sr


def commit(repo):
    from huggingface_hub import HfApi
    i = HfApi().model_info(repo)
    return {'model': repo, 'revision': i.sha, 'changed': str(i.last_modified), 'license': (i.card_data or {}).get('license') if i.card_data else None}


def voice_lines(out, voice, say, sr):
    t, secs = time.time(), 0
    for l in LINES:
        secs += save(out, voice, l['id'], say(l['nl']), sr)
    took = time.time() - t
    log(f'{voice}: {secs:.1f} s of speech in {took:.0f} s')
    return {'voice': voice, 'seconds': round(secs, 1), 'took': round(took, 1), 'rate': sr}


def mini(out, weights='int8'):
    from importlib.metadata import version
    from kittenml import KittenTTS
    repo = 'KittenML/kitten-tts-2-mini'
    m = KittenTTS(repo, backend='torch') if weights == 'fp32' else KittenTTS(repo)
    log(json.dumps(m.config.get('languages', {}).get('nl')), json.dumps(m.voices('nl'), ensure_ascii=False))
    log(json.dumps({k: v for k, v in m.config.items() if k not in ('voices', 'languages', 'models')}, ensure_ascii=False)[:3000])
    made = {**commit(repo), 'kittenml': version('kittenml'), 'weights': weights, 'voices': m.voices('nl'), 'runs': []}
    made['phonemes'] = {l['id']: m.phonemize(l['nl'], 'nl') for l in LINES}
    import numpy as np

    def said(text, name):
        """As the package's generate, but with PRON's names put right in the sounds it reads from."""
        lang, key = m.resolve_voice(name, 'nl')
        out = []
        for i, ps in enumerate(m.phonemize(text, 'nl')):
            for a, b in PRON.items():
                ps = ps.replace(a, b)
            out += [m._chunk(lang, key, ps, 1.0, keep_start=(i == 0)), np.zeros(int(0.15 * m.sample_rate), dtype=np.float32)]
        return np.concatenate(out[:-1])
    for v in m.voices('nl'):
        tag = f"mini-{v['name'].lower()}" + ('' if weights == 'int8' else '-' + weights)
        made['runs'].append(voice_lines(out, tag, lambda t, n=v['name']: said(t, n), m.sample_rate))
    return made


def kitten2(out):
    from importlib.metadata import version
    import torch
    from kittenml import KittenTTS
    torch.set_num_threads(os.cpu_count())
    repo = 'KittenML/kitten-tts-2'
    m = KittenTTS(repo, device='cpu')
    about = {n: {k: v for k, v in s.items() if isinstance(v, (str, int, float)) and k not in ('reference', 'artifacts')} for n, s in m.voices.items()}
    dutch = [n for n, s in about.items() if any(str(v).lower() in ('nl', 'dutch', 'nederlands', 'nl-nl') or 'dutch' in str(v).lower() for v in s.values()) or 'dutch' in n.lower()]
    log('voices:', json.dumps(about, ensure_ascii=False)[:30000])
    log('dutch:', dutch)
    made = {**commit(repo), 'kittenml': version('kittenml'), 'voices': {n: about[n] for n in dutch}, 'all': sorted(about), 'runs': []}
    for n in dutch:
        made['runs'].append(voice_lines(out, 'kitten2-' + n.lower().replace(' ', '-'), lambda t, n=n: m.generate(t, voice=n, normalize=False, advanced={'seed': 7}), m.sample_rate))
    return made


def voxcpm2(out, key):
    from importlib.metadata import version
    from huggingface_hub import snapshot_download
    import numpy as np
    import soundfile as sf
    import torch
    from voxcpm import VoxCPM
    repo = 'openbmb/VoxCPM2'
    path = snapshot_download(repo, local_dir='voxcpm2')
    cpu = open('/proc/cpuinfo').read()
    c = json.load(open(os.path.join(path, 'config.json')))
    if 'avx512_bf16' not in cpu and 'amx_bf16' not in cpu:  # its usual bfloat16 crawls on a processor without it
        c['dtype'] = 'float32'
        json.dump(c, open(os.path.join(path, 'config.json'), 'w'))
    log('dtype', c.get('dtype'), 'bf16' if 'bf16' in cpu else 'no bf16', os.cpu_count(), 'cores')
    torch.set_num_threads(os.cpu_count())
    m = VoxCPM.from_pretrained(path, load_denoiser=False, optimize=False, device='cpu')
    sr = m.tts_model.sample_rate
    made = {**commit(repo), 'voxcpm': version('voxcpm'), 'description': DESIGNS[key], 'first': FIRST, 'runs': []}
    for n in (1, 2):
        torch.manual_seed(100 + n); np.random.seed(100 + n)
        t = time.time()
        x = m.generate(text=f'({DESIGNS[key]}){FIRST}', cfg_value=2.0, inference_timesteps=10)
        voice = f'vox-{key}-{n}'
        ref = f'{voice}.wav'
        sf.write(ref, x, sr)
        log(f'{voice}: designed, {save(out, voice, "first", x, sr):.1f} s in {time.time() - t:.0f} s')
        made['runs'].append(voice_lines(out, voice, lambda t, r=ref: m.generate(text=t, prompt_wav_path=r, prompt_text=FIRST, reference_wav_path=r, cfg_value=2.0, inference_timesteps=10), sr))
    return made


if __name__ == '__main__':
    out, engine, rest = sys.argv[1], sys.argv[2], sys.argv[3:]
    os.makedirs(out, exist_ok=True)
    made = {'mini': mini, 'kitten2': kitten2, 'voxcpm2': voxcpm2}[engine](out, *rest)
    json.dump(made, open(os.path.join(out, 'made-' + '-'.join([engine, *rest]) + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
