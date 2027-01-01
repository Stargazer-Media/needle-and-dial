#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Scores the Dutch audition's recordings (out/VOICE/LINE.mp3) where no one here can listen in Dutch:
  - how natural listeners would likely find it, 1 to 5, as UTMOS guesses it (trained on people's ratings of synthetic voices);
  - which sounds of Dutch a phoneme recognizer hears (wav2vec2, espeak's alphabet), against those the line should have;
  - how sure a language recognizer (VoxLingua107) is that it's Dutch, and what else it might be.

  python3 score.py OUT.json i/n      the i-th of n shares of the voices
"""
import glob, hashlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
# The site's own announcers, in English, for a yardstick: what the same judge gives the voices already on the air, in the
# same kind of lines (IDs, sweepers, "from" lines and the one for trouble).
AIR = {'air-558-alice': 'am558', 'air-879-kore': 'fm879', 'air-whodunit-adam': 'whodunit', 'air-nocturne-george': 'nocturne'}
SAVED = os.path.join(HERE, 'scores.json')


def takes(v):
    if v not in AIR: return sorted(glob.glob(os.path.join(HERE, 'out', v, '*.mp3')))
    own = os.path.join(HERE, '..', '..', 'audio', 'announcements', AIR[v])
    return [f for k in ('legal', 'sweeper', 'trouble', 'from') for f in sorted(glob.glob(os.path.join(own, k + '*.mp3')))][:14]


def digest(v):
    return hashlib.sha256(b''.join(open(f, 'rb').read() for f in takes(v))).hexdigest()[:16]


def main():
    import librosa
    import numpy as np
    import torch
    from transformers import Wav2Vec2FeatureExtractor, Wav2Vec2ForCTC
    from huggingface_hub import hf_hub_download
    torch.set_num_threads(os.cpu_count())
    i, n = (int(x) for x in sys.argv[2].split('/'))
    had = json.load(open(SAVED, encoding='utf-8')) if os.path.exists(SAVED) else {}
    every = sorted([d for d in os.listdir(os.path.join(HERE, 'out')) if len(takes(d)) >= 11] + list(AIR))   # a voice with lines missing waits
    voices = [v for v in every if had.get(v, {}).get('takes') != digest(v)][i::n]   # a voice whose takes haven't changed keeps its scores
    mos = torch.hub.load('tarepan/SpeechMOS:v1.2.0', 'utmos22_strong', trust_repo=True, skip_validation=True).eval()
    P = 'facebook/wav2vec2-lv-60-espeak-cv-ft'
    fe, ctc = Wav2Vec2FeatureExtractor.from_pretrained(P), Wav2Vec2ForCTC.from_pretrained(P).eval()
    sign = {v: k for k, v in json.load(open(hf_hub_download(P, 'vocab.json'), encoding='utf-8')).items()}
    from speechbrain.inference.classifiers import EncoderClassifier
    lid = EncoderClassifier.from_hparams('speechbrain/lang-id-voxlingua107-ecapa', savedir='lid')
    out = {v: had[v] for v in every if v in had and v not in voices and had[v].get('takes') == digest(v)}
    for v in voices:
        rows, whole = {}, []
        for f in takes(v):
            x, _ = librosa.load(f, sr=16000, mono=True)
            x, _ = librosa.effects.trim(x, top_db=45)
            t = torch.from_numpy(x)[None]
            with torch.inference_mode():
                m = float(mos(t, 16000))
                ids = ctc(fe(x, sampling_rate=16000, return_tensors='pt').input_values).logits[0].argmax(-1).tolist()
            seq = [sign[a] for a, b in zip(ids, [None] + ids) if a != b and sign[a] not in ('<pad>', '<s>', '</s>', '<unk>')]
            rows[os.path.basename(f)[:-4]] = {'mos': round(m, 3), 'sounds': ' '.join(seq)}
            whole += [x, np.zeros(4800, dtype=np.float32)]
        w = torch.from_numpy(np.concatenate(whole))
        with torch.inference_mode():
            p = lid.classify_batch(w[None])[0][0].exp()
        top = torch.topk(p, 4)
        names = lid.hparams.label_encoder.decode_torch(top.indices[None])[0]
        out[v] = {'takes': digest(v), 'mos': round(float(np.mean([r['mos'] for r in rows.values()])), 3), 'language': [[a, round(float(b), 4)] for a, b in zip(names, top.values)], 'lines': rows}
        print(v, out[v]['mos'], out[v]['language'], flush=True)
    json.dump(out, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
