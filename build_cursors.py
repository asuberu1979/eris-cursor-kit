#!/usr/bin/env python3
"""あなたのキャラで Windows カーソルを作るキット

使い方:
  1. このフォルダに character.png（白背景か透過のチビキャラ画像）を置く
     （character.jpg / character.webp でも可）
  2. python3 build_cursors.py を実行する
  3. output/ に .cur / .ani と install.bat / uninstall.bat ができる
  4. output/install.bat をダブルクリックすれば、その場でカーソルが変わる

必要なもの: Python 3 と Pillow（pip install Pillow）
"""
from PIL import Image, ImageDraw
import glob, io, math, os, struct

# ===== 調整ポイント（ここだけ触ればだいたい済みます）=====
NAME = 'mychara'                 # カーソル名（ファイル名とスキーム名・半角英数）
HOTSPOT_LINK = (0.85, 0.20)      # リンク用カーソル: 当たる点（キャラ画像内の割合 x, y）
                                 # 手を挙げた指先に合わせると気持ちいい
FACE_CROP = (0.16, 0.02, 0.88, 0.60)  # テキスト用: 顔の切り抜き範囲（割合 x0, y0, x1, y1）
SPARKLE = (246, 197, 68)         # 待ち時間アニメのキラキラの色（RGB）
# ========================================================

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, 'output')
os.makedirs(OUT, exist_ok=True)
MASTER = 256


def load_character():
    hits = sorted(glob.glob(os.path.join(BASE, 'character.*')))
    hits = [h for h in hits if h.lower().rsplit('.', 1)[-1] in ('png', 'jpg', 'jpeg', 'webp')]
    if not hits:
        raise SystemExit('character.png（.jpg / .webp でも可）をこのフォルダに置いてください')
    im = Image.open(hits[0]).convert('RGBA')
    # 速さのために最大1024pxに縮小
    if max(im.size) > 1024:
        im.thumbnail((1024, 1024), Image.LANCZOS)
    alpha = im.getchannel('A')
    if alpha.getextrema()[0] < 250:
        return im.crop(alpha.getbbox())          # すでに透過画像
    # 白背景を輝度キーで抜く（境界は柔らかく）
    rgb = im.convert('RGB')
    px = rgb.load()
    a = Image.new('L', im.size, 255)
    ap = a.load()
    for y in range(im.height):
        for x in range(im.width):
            m = min(px[x, y])
            if m > 245:
                ap[x, y] = 0
            elif m > 225:
                ap[x, y] = int(255 * (245 - m) / 20)
    im.putalpha(a)
    return im.crop(a.getbbox())


def fit(img, box_w, box_h):
    s = min(box_w / img.width, box_h / img.height)
    return img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.LANCZOS)


def write_cur(img, hotspot_frac, path):
    """複数サイズ同梱の .cur を書く"""
    sizes = [32, 48, 64, 128, 256]
    entries, blobs, data = [], [], bytearray()
    for s in sizes:
        r = img.resize((s, s), Image.LANCZOS) if img.size != (s, s) else img
        buf = io.BytesIO(); r.save(buf, format='PNG')
        entries.append((s, buf.getvalue()))
    data += struct.pack('<HHH', 0, 2, len(entries))
    offset = 6 + 16 * len(entries)
    for s, png in entries:
        hx = min(s - 1, max(0, round(hotspot_frac[0] * s)))
        hy = min(s - 1, max(0, round(hotspot_frac[1] * s)))
        data += struct.pack('<BBBBHHII', s if s < 256 else 0, s if s < 256 else 0, 0, 0, hx, hy, len(png), offset)
        blobs.append(png); offset += len(png)
    for png in blobs:
        data += png
    open(path, 'wb').write(bytes(data))
    print('cur:', os.path.basename(path))


def cur_bytes(img, hotspot_frac):
    entries = []
    for s in (32, 48):
        r = img.resize((s, s), Image.LANCZOS)
        buf = io.BytesIO(); r.save(buf, format='PNG')
        entries.append((s, buf.getvalue()))
    data = bytearray(struct.pack('<HHH', 0, 2, len(entries)))
    offset = 6 + 16 * len(entries); blobs = []
    for s, png in entries:
        hx = min(s - 1, max(0, round(hotspot_frac[0] * s)))
        hy = min(s - 1, max(0, round(hotspot_frac[1] * s)))
        data += struct.pack('<BBBBHHII', s, s, 0, 0, hx, hy, len(png), offset)
        blobs.append(png); offset += len(png)
    for png in blobs:
        data += png
    return bytes(data)


def write_ani(frames, hotspot_frac, path, jiffies=6):
    curs = [cur_bytes(f, hotspot_frac) for f in frames]
    n = len(frames)
    anih = struct.pack('<IIIIIIIII', 36, n, n, 0, 0, 32, 32, 32, 0x01)
    rate = b'rate' + struct.pack('<I', 4 * n) + b''.join(struct.pack('<I', jiffies) for _ in range(n))
    fram = b''
    for c in curs:
        chunk = b'icon' + struct.pack('<I', len(c)) + c
        if len(c) % 2:
            chunk += b'\x00'
        fram += chunk
    list_chunk = b'LIST' + struct.pack('<I', 4 + len(fram)) + b'fram' + fram
    body = b'ACON' + b'anih' + struct.pack('<I', 36) + anih + rate + list_chunk
    open(path, 'wb').write(b'RIFF' + struct.pack('<I', len(body)) + body)
    print('ani:', os.path.basename(path))


def sparkle(draw, cx, cy, r, color):
    draw.polygon([(cx, cy - r), (cx + r * 0.18, cy - r * 0.18), (cx + r, cy), (cx + r * 0.18, cy + r * 0.18),
                  (cx, cy + r), (cx - r * 0.18, cy + r * 0.18), (cx - r, cy), (cx - r * 0.18, cy - r * 0.18)],
                 fill=color + (235,))


chara = load_character()
print('character:', chara.size)

# ---------- 通常: 白い矢印（コード描画）＋ 右下にキャラ ----------
canvas = Image.new('RGBA', (MASTER, MASTER), (0, 0, 0, 0))
ch = fit(chara, 190, 190)
canvas.alpha_composite(ch, (MASTER - ch.width - 4, MASTER - ch.height - 2))
d = ImageDraw.Draw(canvas)
arrow = [(12, 4), (12, 118), (48, 88), (66, 132), (84, 124), (66, 80), (102, 80)]
d.polygon(arrow, fill=(255, 255, 255, 255), outline=(30, 30, 30, 255), width=5)
write_cur(canvas, (12 / MASTER, 4 / MASTER), f'{OUT}/{NAME}-normal.cur')
canvas.save(f'{OUT}/preview-normal.png')
NORMAL_IMG, NORMAL_HOT = canvas, (12 / MASTER, 4 / MASTER)

# ---------- リンク: キャラ単体、当たる点は指先 ----------
canvas = Image.new('RGBA', (MASTER, MASTER), (0, 0, 0, 0))
ch = fit(chara, 246, 246)
ox, oy = (MASTER - ch.width) // 2, MASTER - ch.height - 2
canvas.alpha_composite(ch, (ox, oy))
hx = (ox + HOTSPOT_LINK[0] * ch.width) / MASTER
hy = (oy + HOTSPOT_LINK[1] * ch.height) / MASTER
write_cur(canvas, (hx, hy), f'{OUT}/{NAME}-link.cur')
canvas.save(f'{OUT}/preview-link.png')
LINK_IMG, LINK_HOT = canvas, (hx, hy)

# ---------- テキスト: 顔の切り抜き ----------
cw, chh = chara.size
x0, y0, x1, y1 = FACE_CROP
face = chara.crop((int(cw * x0), int(chh * y0), int(cw * x1), int(chh * y1)))
canvas = Image.new('RGBA', (MASTER, MASTER), (0, 0, 0, 0))
fc = fit(face, 246, 246)
canvas.alpha_composite(fc, ((MASTER - fc.width) // 2, (MASTER - fc.height) // 2))
write_cur(canvas, (0.5, 0.5), f'{OUT}/{NAME}-text.cur')
canvas.save(f'{OUT}/preview-text.png')
TEXT_IMG = canvas

# ---------- 待ち時間 / バックグラウンド: キラキラ回転アニメ ----------
frames = []
NFR = 12
for i in range(NFR):
    canvas = Image.new('RGBA', (MASTER, MASTER), (0, 0, 0, 0))
    ch = fit(chara, 216, 216)
    canvas.alpha_composite(ch, ((MASTER - ch.width) // 2, MASTER - ch.height - 2))
    dd = ImageDraw.Draw(canvas)
    for k in range(5):
        ang = 2 * math.pi * (i / NFR + k / 5)
        sparkle(dd, MASTER / 2 + 104 * math.cos(ang), 108 + 96 * math.sin(ang), 13, SPARKLE)
    frames.append(canvas)
write_ani(frames, (0.5, 0.42), f'{OUT}/{NAME}-busy.ani')
write_ani(frames[::2], (0.5, 0.42), f'{OUT}/{NAME}-working.ani')
frames[0].save(f'{OUT}/preview-busy.png')

# ---------- install.bat / uninstall.bat（名前を差し込んで生成）----------
PS = ("powershell -NoProfile -ExecutionPolicy Bypass -Command \"Add-Type -TypeDefinition "
      "'using System; using System.Runtime.InteropServices; public static class CR { "
      "[DllImport(\\\"user32.dll\\\")] public static extern bool SystemParametersInfo(int a, int b, int c, int d); }'; "
      "[CR]::SystemParametersInfo(0x57, 0, 0, 3) | Out-Null\"")
roles = [('Arrow', 'normal'), ('Help', 'normal'), ('AppStarting', 'working'), ('Wait', 'busy'),
         ('Crosshair', 'text'), ('IBeam', 'text'), ('NWPen', 'normal'), ('No', 'normal'),
         ('SizeNS', 'normal'), ('SizeWE', 'normal'), ('SizeNWSE', 'normal'), ('SizeNESW', 'normal'),
         ('SizeAll', 'normal'), ('UpArrow', 'normal'), ('Hand', 'link')]
ext = {'normal': 'cur', 'link': 'cur', 'text': 'cur', 'busy': 'ani', 'working': 'ani'}
lines = ['@echo off', 'chcp 65001 >nul',
         f'rem {NAME} cursor set - installer (no admin rights needed)',
         'set DEST=%USERPROFILE%\\' + NAME + 'Cursors',
         'if not exist "%DEST%" mkdir "%DEST%"']
for kind in ('normal', 'link', 'text', 'busy', 'working'):
    lines.append(f'copy /y "%~dp0{NAME}-{kind}.{ext[kind]}" "%DEST%\\" >nul')
for role, kind in roles:
    lines.append(f'reg add "HKCU\\Control Panel\\Cursors" /v {role} /t REG_EXPAND_SZ /d "%DEST%\\{NAME}-{kind}.{ext[kind]}" /f >nul')
lines.append(f'reg add "HKCU\\Control Panel\\Cursors" /ve /t REG_SZ /d "{NAME}" /f >nul')
scheme = ','.join(f'%DEST%\\{NAME}-{kind}.{ext[kind]}' for _, kind in roles)
lines.append(f'reg add "HKCU\\Control Panel\\Cursors\\Schemes" /v "{NAME}" /t REG_EXPAND_SZ /d "{scheme}" /f >nul')
lines += ['rem Reload the cursor scheme in the current session', PS, 'echo.', f'echo  {NAME} cursor set is now active. Enjoy!', 'echo.', 'pause']
open(f'{OUT}/install.bat', 'w', newline='\r\n').write('\n'.join(lines) + '\n')

lines = ['@echo off', 'chcp 65001 >nul', 'rem Revert to the Windows default cursor scheme.',
         'reg add "HKCU\\Control Panel\\Cursors" /ve /t REG_SZ /d "" /f >nul',
         'for %%V in (Arrow Help AppStarting Wait Crosshair IBeam NWPen No SizeNS SizeWE SizeNWSE SizeNESW SizeAll UpArrow Hand) do reg delete "HKCU\\Control Panel\\Cursors" /v %%V /f >nul 2>&1',
         f'reg delete "HKCU\\Control Panel\\Cursors\\Schemes" /v "{NAME}" /f >nul 2>&1',
         PS, 'echo Reverted to the Windows default cursors.', 'pause']
open(f'{OUT}/uninstall.bat', 'w', newline='\r\n').write('\n'.join(lines) + '\n')
print('bat: install.bat / uninstall.bat')

# ---------- Mac用: Mousecape の .cape も書き出す ----------
import plistlib

POINTS = 32  # カーソルの論理サイズ（ポイント）

def _png(img, px):
    b = io.BytesIO(); img.resize((px, px), Image.LANCZOS).save(b, format='PNG')
    return b.getvalue()

def _stack(frames, px):
    tall = Image.new('RGBA', (px, px * len(frames)))
    for i, f in enumerate(frames):
        tall.alpha_composite(f.resize((px, px), Image.LANCZOS), (0, i * px))
    b = io.BytesIO(); tall.save(b, format='PNG')
    return b.getvalue()

def _cursor(img, hot, frames=None, duration=0.1):
    if frames is None:
        reps, fc, dur = [_png(img, POINTS), _png(img, POINTS * 2)], 1, 1.0
    else:
        reps, fc, dur = [_stack(frames, POINTS), _stack(frames, POINTS * 2)], len(frames), duration
    return {'FrameCount': fc, 'FrameDuration': dur,
            'HotSpotX': hot[0] * POINTS, 'HotSpotY': hot[1] * POINTS,
            'PointsWide': POINTS, 'PointsHigh': POINTS, 'Representations': reps}

cape = {
    'Author': 'make-your-own cursor kit', 'CapeName': NAME + ' cursors', 'CapeVersion': 1.0,
    'Cloud': False, 'HiDPI': True, 'Identifier': 'local.cursors.' + NAME,
    'MinimumVersion': 2.0, 'Version': 2.0,
    'Cursors': {
        'com.apple.coregraphics.Arrow': _cursor(NORMAL_IMG, NORMAL_HOT),
        'com.apple.cursor.2': _cursor(LINK_IMG, LINK_HOT),                    # Link（指差し）
        'com.apple.coregraphics.IBeam': _cursor(TEXT_IMG, (0.5, 0.5)),
        'com.apple.coregraphics.Wait': _cursor(None, (0.5, 0.42), frames=frames),
        'com.apple.cursor.4': _cursor(None, (0.5, 0.42), frames=frames),     # Busy
    },
}
with open(f'{OUT}/{NAME}.cape', 'wb') as fp:
    plistlib.dump(cape, fp)
print('cape:', f'{NAME}.cape')
print('done ->', OUT)
