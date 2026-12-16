#!/usr/bin/env python3
"""Generate deterministic sample files (JPEG, PNG, PDF, ZIP, text) for the recovery tests.
usage: mkpayload.py OUTDIR   -> OUTDIR/{photo1.jpg,photo2.jpg,pic.png,doc.pdf,arch.zip,notes.txt} + SHA256SUMS"""
import sys, os, random, zipfile, hashlib, io
from PIL import Image
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
rnd = random.Random(1234)
def noise(w, h):
    img = Image.new('RGB', (w, h))
    px = img.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = ((x * 3 + rnd.randrange(60)) % 256, (y * 2 + rnd.randrange(60)) % 256, (x + y + rnd.randrange(120)) % 256)
    return img
noise(640, 480).save(out + '/photo1.jpg', 'JPEG', quality=90)
noise(800, 600).save(out + '/photo2.jpg', 'JPEG', quality=85)
noise(320, 240).save(out + '/pic.png', 'PNG')
body = bytes(rnd.randrange(256) for _ in range(150000))
body = body.hex().encode()   # keep the stream printable
head = (b'%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n'
        b'3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]/Contents 4 0 R>>endobj\n')
pdf = head + b'4 0 obj<</Length ' + str(len(body)).encode() + b'>>stream\n' + body + b'\nendstream\nendobj\ntrailer<</Root 1 0 R>>\n%%EOF\n'
open(out + '/doc.pdf', 'wb').write(pdf)
with zipfile.ZipFile(out + '/arch.zip', 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('data1.bin', bytes(rnd.randrange(256) for _ in range(100000)))
    z.writestr('readme.txt', 'sample archive\n' * 200)
open(out + '/notes.txt', 'w').write(''.join('line %d of the recovery test file\n' % i for i in range(5000)))
with open(out + '/SHA256SUMS', 'w') as f:
    for n in sorted(os.listdir(out)):
        if n != 'SHA256SUMS': f.write('%s  %s\n' % (hashlib.sha256(open(out + '/' + n, 'rb').read()).hexdigest(), n))
print(open(out + '/SHA256SUMS').read())
