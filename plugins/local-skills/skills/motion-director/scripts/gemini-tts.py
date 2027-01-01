#!/usr/bin/env python3
"""Render one or two Korean speakers to WAV through the Gemini API."""
import argparse
import base64
import http.client
import io
import importlib.util
import json
from pathlib import Path
import sys
import wave

MODEL = 'gemini-3.8-flash-tts'


def key():
    if sys.platform == 'darwin':
        source = (Path.home() / '.local/share/dotfiles/personal_secrets.py').resolve()
        if source.name == 'personal_secrets.py' and source.is_file():
            spec = importlib.util.spec_from_file_location('personal_secrets', source)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            try:
                if not module.personal_context():
                    raise SystemExit('Gemini requires a personal Git context.')
                return module.lookup('GEMINI_API_KEY')
            except Exception:
                raise SystemExit('Gemini unavailable. Check Bitwarden enrollment.') from None
    raise SystemExit('Install the dotfiles Bitwarden bindings.')


def request(turns):
    voices = {}
    content = []
    for turn in turns:
        speaker = turn.get('speaker', 'A')
        voice = turn.get('voice', 'Fola' if speaker == 'A' else 'Rami')
        if not turn['text'].strip() or voices.setdefault(speaker, voice) != voice:
            raise SystemExit('Use nonempty lines and a consistent voice per speaker.')
        meta = dict(type='speech_metadata', speaker=speaker,
                    style=turn.get('style', '자연스러운 한국어 일상 대화. 과장 없이 담담하게.'))
        content.append(dict(type='text', text=turn['text'], annotations=[meta]))
    if not 1 <= len(voices) <= 2:
        raise SystemExit('Use one or two speakers.')
    if len(voices) == 1:
        config = [dict(voice=next(iter(voices.values())))]
        for item in content:
            del item['annotations'][0]['speaker']
    else:
        config = dict(speakers=[dict(speaker=s, voice=v) for s, v in voices.items()])
    return dict(model=MODEL, input=[dict(type='user_input', content=content)],
                response_format=dict(type='audio'), generation_config=dict(speech_config=config))


def render(payload):
    conn = http.client.HTTPSConnection('generativelanguage.googleapis.com', timeout=120)
    try:
        conn.request('POST', '/v1beta/interactions', json.dumps(payload),
                     {'Content-Type': 'application/json', 'x-goog-api-key': key()})
        response = conn.getresponse()
        raw = response.read()
        if response.status != 200:
            raise SystemExit(f'Gemini HTTP {response.status}. Check model access and quota.')
    finally:
        conn.close()
    result = json.loads(raw)
    clips = [part for step in result.get('steps', []) if step['type'] == 'model_output'
             for part in step['content'] if part['type'] == 'audio' and part.get('data')]
    if not clips:
        raise SystemExit('Gemini returned no audio.')
    audio = base64.b64decode(clips[-1]['data'], validate=True)
    with wave.open(io.BytesIO(audio)) as wav:
        if not wav.getnframes():
            raise SystemExit('Empty WAV.')
        print(f'{MODEL} {wav.getnframes()/wav.getframerate():.2f}s {wav.getframerate()} Hz')
    return audio


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('lines', nargs='*', help='Alternating Fola and Rami lines, or JSON array on stdin')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Choose a new output path.')
    turns = [dict(speaker='AB'[i % 2], text=t) for i, t in enumerate(args.lines)] or json.load(sys.stdin)
    audio = render(request(turns))
    with args.output.open('xb') as out:
        out.write(audio)
