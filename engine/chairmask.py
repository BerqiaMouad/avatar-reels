"""Occluder masks for demo2: person (RVM alpha, choked 1 px, 0.8 px feather) U static chair per shot.
Chair = BiRefNet salient object minus the dilated person, max over 3 frames of the shot (locked cameras, so the chair is static).
   <matting venv>/python src/chairmask2.py <cut frames, comma sep>      (reads assets/v60, matte/alpha; writes assets/m60)"""
import sys, os, glob, cv2, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import mlib
N = len(glob.glob('assets/v60/*.jpg')); cuts = [0] + [int(x) for x in sys.argv[1].split(',')] + [N]
bir = mlib.BiRefNet('ZhengPeng7/BiRefNet', size=1024); os.makedirs('assets/m60', exist_ok=True); os.makedirs('assets/p60', exist_ok=True)   # p60 = person only (RVM), for bodyMask
k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)); k15 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
CH = {}
SKIP = {int(x) for x in os.environ.get('SKIP', '').split(',') if x}
SHARE = dict(x.split('=') for x in os.environ.get('SHARE', '').split(',') if x)
for si in range(len(cuts) - 1):
    a0, a1 = cuts[si], cuts[si + 1]; acc = None
    if si in SKIP:                                                        # MG plate: nothing occludes
        out = np.zeros((1920, 1080, 4), np.uint8)
        for fi in range(a0, a1): cv2.imwrite(f'assets/m60/{fi + 1:04d}.png', out, [cv2.IMWRITE_PNG_COMPRESSION, 3])
        print('shot', si, 'skipped'); continue
    for fi in (a0 + 3, (a0 + a1) // 2, a1 - 4):
        img = cv2.cvtColor(cv2.imread(f'assets/v60/{fi + 1:04d}.jpg'), cv2.COLOR_BGR2RGB)
        p = cv2.imread(f'matte/alpha/{fi:05d}.png', 0).astype(np.float32) / 255
        pd = cv2.dilate((p > 0.3).astype(np.uint8), k15).astype(np.float32)
        bg = np.median(img[pd < 0.5].reshape(-1, 3), axis=0)              # person painted out with the set colour -> the chair is the salient object
        img2 = img.copy(); img2[pd > 0.5] = bg
        s = np.maximum(bir.one(img), bir.one(img2))
        c = np.clip(s - pd, 0, 1); acc = c if acc is None else np.maximum(acc, c)
    # keep the largest blob(s) only (the chair), drop speckle
    n, lab, st, _ = cv2.connectedComponentsWithStats((acc > 0.5).astype(np.uint8))
    keep = np.zeros_like(acc)
    for j in range(1, n):
        if st[j, cv2.CC_STAT_AREA] > 4000: keep[lab == j] = 1
    chair = cv2.GaussianBlur(cv2.erode(acc * cv2.dilate(keep, k15), k3, iterations=2), (0, 0), 1.2); CH[si] = chair   # choke 2 px: no set-colour fringe
    for k, v in SHARE.items():
        if int(v) == si and int(k) in CH: chair = np.maximum(chair, CH[int(k)]); CH[si] = chair
    cv2.imwrite(f'renders/chair_{si}.png', (chair * 255).astype(np.uint8))
    print('shot', si, a0, a1, 'chair px', int((chair > 0.5).sum()))
    for fi in range(a0, a1):
        a = cv2.imread(f'matte/alpha/{fi:05d}.png', 0)
        a = cv2.GaussianBlur(cv2.erode(a, k3, iterations=1), (0, 0), 0.8).astype(np.float32) / 255
        m = np.maximum(a, chair)
        out = np.zeros((*m.shape, 4), np.uint8); out[:, :, 3] = (m * 255).astype(np.uint8)
        cv2.imwrite(f'assets/m60/{fi + 1:04d}.png', out, [cv2.IMWRITE_PNG_COMPRESSION, 3])
        out[:, :, 3] = (a * 255).astype(np.uint8); cv2.imwrite(f'assets/p60/{fi + 1:04d}.png', out, [cv2.IMWRITE_PNG_COMPRESSION, 3])
print(len(glob.glob('assets/m60/*.png')), 'masks')
