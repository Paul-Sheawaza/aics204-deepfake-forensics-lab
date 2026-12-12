#!/usr/bin/env python3
"""AICS-204 analysis helpers (Pillow + ffmpeg only). Run from the Academy package
root (the folder containing casefiles/ and labtools/). Evidence is never modified.

  python lab_analysis.py image    # localisation of differences vs reference (threshold 30)
  python lab_analysis.py audio    # 0.25 s window RMS differences (via labtools/audio_triage.py)
  python lab_analysis.py video    # per-frame mean pixel difference (threshold 0.02)
  python lab_analysis.py strip    # frame-counter strip for frames 13-19
  python lab_analysis.py tamper   # 1-pixel change on a scratch copy; hash check fails, original passes
  python lab_analysis.py all
Outputs go to --out (default results/repro)."""
import argparse, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageChops, ImageStat, ImageDraw

CASE = Path('casefiles')

def image(out):
    ref = Image.open(CASE/'image_reference.png').convert('RGB')
    lines = []
    for n in ['image_edited.png', 'image_benign_adjustment.png', 'image_clean_recompressed.jpg']:
        q = Image.open(CASE/n).convert('RGB')
        r, g, b = ImageChops.difference(ref, q).split()
        d = ImageChops.lighter(ImageChops.lighter(r, g), b)
        mask = d.point(lambda v: 255 if v > 30 else 0)
        share = mask.histogram()[255] / (d.width * d.height) * 100
        lines.append(f"{n}: max_diff={d.getextrema()[1]}  pixels_over_30={share:.2f}%  bounding_box(x1,y1,x2,y2)={mask.getbbox()}")
    emit(out/'image_localisation.txt', lines)

def audio(out):
    j = out/'audio_metrics.json'
    subprocess.run([sys.executable, 'labtools/audio_triage.py', '--output', str(j)], check=True, stdout=subprocess.DEVNULL)
    m = json.load(open(j))
    emit(out/'audio_windows.txt', [f"{w['start_seconds']:5.2f}s  rms_diff={w['rms_reference_difference']:.6f}" for w in m['windows']])

def frames(video, dest):
    dest.mkdir(parents=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-i', str(CASE/video), str(dest/'f_%03d.png')], check=True)

def video(out):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); frames('video_reference.mp4', t/'ref'); frames('video_temporal_edit.mp4', t/'qry')
        lines = ['frame  mean_diff_vs_reference  flag(>0.02)']
        for i in range(1, len(list((t/'ref').iterdir())) + 1):
            a = Image.open(t/'ref'/f'f_{i:03d}.png').convert('RGB'); b = Image.open(t/'qry'/f'f_{i:03d}.png').convert('RGB')
            m = sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3
            lines.append(f"{i-1:5d}  {m:8.3f}  {'<<<' if m > 0.02 else ''}")
    emit(out/'video_perframe.txt', lines)

def strip(out):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); rows = []
        for tag, f in [('reference', 'video_reference.mp4'), ('edited', 'video_temporal_edit.mp4')]:
            (t/tag).mkdir()
            subprocess.run(['ffmpeg', '-v', 'error', '-i', str(CASE/f), '-vf', "select='between(n,13,19)'", '-fps_mode', 'passthrough', str(t/tag/'f_%02d.png')], check=True)
            rows.append((tag, sorted(os.listdir(t/tag))))
        cw, ch = 170, 40
        sheet = Image.new('RGB', (120 + cw*7, (ch+4)*2 + 30), 'white'); d = ImageDraw.Draw(sheet)
        for c in range(7): d.text((120 + c*cw + 5, 2), f'frame {13+c}', fill='black')
        for r, (tag, files) in enumerate(rows):
            d.text((5, 30 + r*(ch+4) + 10), tag, fill='black')
            for c, fn in enumerate(files):
                sheet.paste(Image.open(t/tag/fn).convert('RGB').crop((568, 298, 738, 338)), (120 + c*cw, 24 + r*(ch+4)))
        sheet.save(out/'counter_strip.png')
    emit(out/'counter_strip.txt', [f'saved {out/"counter_strip.png"} {sheet.size}'])

def tamper(out):
    with tempfile.TemporaryDirectory() as t:
        copy = Path(t)/'casefiles'; shutil.copytree(CASE, copy)
        p = copy/'image_reference.png'; os.chmod(p, 0o644)
        im = Image.open(p).convert('RGB'); px = im.load(); r, g, b = px[0, 0]; px[0, 0] = (r, g, (b+1) % 256); im.save(p)
        lines = [f'pixel (0,0) blue channel {b} -> {(b+1) % 256}']
        for label, directory in [('tampered copy', copy), ('original', CASE)]:
            j = out/f"tamper_{label.split()[0]}_check.json"
            subprocess.run([sys.executable, 'labtools/provenance_check.py', '--directory', str(directory), '--output', str(j)], check=True, stdout=subprocess.DEVNULL)
            d = json.load(open(j))
            lines.append(f"{label}: pass={d['pass']} mismatches={[c['file'] for c in d['checks'] if not c['match']]}")
    emit(out/'tamper_test.txt', lines)

def emit(path, lines):
    path.write_text('\n'.join(lines) + '\n'); print(f'--- {path.name}'); print('\n'.join(lines))

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('step', choices=['image', 'audio', 'video', 'strip', 'tamper', 'all']); ap.add_argument('--out', default='results/repro')
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for s in (['image', 'audio', 'video', 'strip', 'tamper'] if a.step == 'all' else [a.step]):
        globals()[s](out)
