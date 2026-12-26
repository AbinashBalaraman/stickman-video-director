#!/usr/bin/env python3
"""Offline renderer behavior checks with disposable synthetic media; no API calls."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

root = Path(__file__).resolve().parents[2]
path = root / 'skills/directing-stickman-videos/scripts/a6_finish.py'
spec = importlib.util.spec_from_file_location('a6_finish', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

original_open = Path.open


def legacy_open(path, mode='r', buffering=-1, encoding=None, **kwargs):
    # Exercise the same fallback on UTF-8 hosts and on Windows.
    if 'b' not in mode and encoding in (None, 'locale'):
        encoding = 'cp1252'
    return original_open(path, mode, buffering, encoding, **kwargs)


with tempfile.TemporaryDirectory(prefix='a6-finish-test-') as name:
    tmp = Path(name)
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                    'color=c=0x382638:s=360x640:r=24:d=2', '-c:v', 'libx264',
                    '-pix_fmt', 'yuv420p', str(tmp / 'picture.mp4')], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                    'sine=frequency=440:duration=2', '-c:a', 'aac',
                    str(tmp / 'mix.m4a')], check=True)
    cfg = {'picture': 'picture.mp4', 'audio': 'mix.m4a', 'script': 'Go go now.',
           'title': ['WHAT IF', 'TIME STOPPED?'],
           'cues': [{'start': 0, 'end': 2, 'text': 'GO GO NOW.'}],
           'words': [{'start': 0, 'end': .5, 'word': 'Go'},
                     {'start': .5, 'end': 1, 'word': 'go'},
                     {'start': 1, 'end': 1.7, 'word': 'now.'}]}
    config = tmp / 'config.json'
    font = path.parents[1] / 'assets/fonts/Anton.ttf'
    cfg.update(caption_font=str(font), title_font=str(font))
    config.write_text(json.dumps(cfg))
    assert module.render(config, validate_only=True)['validated']
    for field in ('words', 'cues'):
        invalid = copy.deepcopy(cfg)
        invalid[field][0]['end'] = -1
        config.write_text(json.dumps(invalid))
        try:
            module.render(config, validate_only=True)
        except ValueError:
            pass
        else:
            raise AssertionError(f'Invalid {field} accepted')
    invalid = copy.deepcopy(cfg)
    invalid['script'] = 'Missing words.'
    config.write_text(json.dumps(invalid))
    try:
        module.render(config, validate_only=True)
    except ValueError:
        pass
    else:
        raise AssertionError('Missing narration accepted')
    # Repeated GO must highlight one positional token, not both occurrences.
    first = module.caption_layer('GO GO NOW.', 0, 360, 640, font)
    second = module.caption_layer('GO GO NOW.', 1, 360, 640, font)
    amber1 = {x for x in range(360) for y in range(first.height)
              if first.getpixel((x, y))[:3] == (255, 203, 74)}
    amber2 = {x for x in range(360) for y in range(second.height)
              if second.getpixel((x, y))[:3] == (255, 203, 74)}
    assert amber1 and amber2 and max(amber1) < min(amber2)
    line = '¡Más café hoy!'
    cfg['script'] = cfg['cues'][0]['text'] = line
    for word, text in zip(cfg['words'], line.split()):
        word['word'] = text
    with patch.object(Path, 'open', legacy_open):
        for codec in ('utf-8', 'utf-8-sig'):
            config.write_text(json.dumps(cfg, ensure_ascii=False), encoding=codec)
            assert module.prepare(config)[0]['script'] == line
        # Escaped JSON can pass validation even when subtitle output is broken.
        config.write_text(json.dumps(cfg), encoding='utf-8')
        result = module.render(config, tmp / 'final')
    manifest = json.loads((tmp / 'final/manifest.json').read_text())
    assert result['decode_pass'] and result['audio_packets_copied']
    assert manifest['creator_watermark'] is False and manifest['generation_calls'] == 0
    srt = (tmp / 'final/captions.srt').read_text(encoding='utf-8')
    assert srt == '1\n00:00:00,000 --> 00:00:02,000\n¡MÁS CAFÉ HOY!\n'
    try:
        module.render(config, tmp / 'final')
    except ValueError:
        pass
    else:
        raise AssertionError('Existing output directory overwritten')
print('A6 offline renderer: exact text/timing guards, positional highlight, no watermark,')
print('AAC preservation, decode, SRT and no-overwrite behavior PASS. No generation calls.')
