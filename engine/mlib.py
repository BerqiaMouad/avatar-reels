"""Matting models + post-processing shared by bench.py and matte_video.py.

Every model is a callable class: m.run(frames) where frames is an iterable of uint8 RGB HxWx3 numpy arrays
from ONE continuous shot; it yields float32 alpha HxW in [0,1] (and optionally a foreground estimate).
Call m.reset() between shots (camera cuts) for the temporal models.
"""
import os, sys, time
import numpy as np
import torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
DEV = torch.device('mps' if torch.backends.mps.is_available() else 'cpu')


def _sync():
    if DEV.type == 'mps':
        torch.mps.synchronize()


def to_t(img):  # uint8 HxWx3 -> float 1x3xHxW on device
    return torch.from_numpy(np.ascontiguousarray(img)).to(DEV).permute(2, 0, 1)[None].float() / 255.


# ---------------------------------------------------------------- RVM (Lin et al. 2021), recurrent, auxiliary-free
class RVM:
    def __init__(self, variant='resnet50', downsample=None):
        self.m = torch.hub.load('PeterL1n/RobustVideoMatting', variant, trust_repo=True, verbose=False).eval().to(DEV)
        self.ds = downsample
        self.reset()

    def reset(self):
        self.rec = [None] * 4

    @torch.inference_mode()
    def run(self, frames):
        for img in frames:
            h, w = img.shape[:2]
            ds = self.ds or min(1.0, 512 / max(h, w))  # RVM guide: ~0.25 at 1080p-4K edge 1920-2048 -> 512 internal
            x = to_t(img)
            fgr, pha, *self.rec = self.m(x, *self.rec, downsample_ratio=ds)
            yield pha[0, 0].float().cpu().numpy(), fgr[0].permute(1, 2, 0).float().cpu().numpy()


# ---------------------------------------------------------------- BiRefNet family (Zheng et al. 2024), per frame
class BiRefNet:
    def __init__(self, repo='ZhengPeng7/BiRefNet_HR-matting', size=None, half=True):
        from transformers import AutoModelForImageSegmentation
        self.m = AutoModelForImageSegmentation.from_pretrained(repo, trust_remote_code=True).eval().to(DEV)
        self.half = half
        if half:
            self.m.half()
        self.size = size or (2048 if 'HR' in repo else 1024)
        self.mean = torch.tensor([0.485, 0.456, 0.406], device=DEV).view(1, 3, 1, 1)
        self.std = torch.tensor([0.229, 0.224, 0.225], device=DEV).view(1, 3, 1, 1)

    def reset(self):
        pass

    @torch.inference_mode()
    def one(self, img):
        h, w = img.shape[:2]
        x = F.interpolate(to_t(img), size=(self.size, self.size), mode='bilinear', align_corners=False)
        x = (x - self.mean) / self.std
        if self.half:
            x = x.half()
        p = self.m(x)[-1].sigmoid().float()
        p = F.interpolate(p, size=(h, w), mode='bilinear', align_corners=False)
        return p[0, 0].cpu().numpy()

    def run(self, frames):
        for img in frames:
            yield self.one(img), None


# ---------------------------------------------------------------- rembg (u2net / isnet) baseline, per frame, CPU onnx
class Rembg:
    def __init__(self, name='isnet-general-use'):
        from rembg import new_session
        self.s = new_session(name)

    def reset(self):
        pass

    def run(self, frames):
        from rembg import remove
        from PIL import Image
        for img in frames:
            m = remove(Image.fromarray(img), session=self.s, only_mask=True, post_process_mask=False)
            yield np.asarray(m, np.float32) / 255., None


# ---------------------------------------------------------------- MatAnyone2 (Yang et al. CVPR 2026), mask-guided memory propagation
class MatAnyone2:
    """First-frame mask comes from BiRefNet-HR-matting (thresholded) unless a mask_fn is given.
    max_side: processing size of the SHORT side (MatAnyone2 --max-size semantics); output upsampled back."""

    def __init__(self, max_size=720, warmup=10, seg=None, person_only=True):
        sys.path.insert(0, os.path.join(HERE, 'src', 'MatAnyone2'))
        from matanyone2.model.matanyone2 import MatAnyone2 as Net
        from matanyone2.inference.inference_core import InferenceCore
        self.Net, self.IC = Net, InferenceCore
        self.net = Net.from_pretrained('PeiqingYang/MatAnyone2').to(DEV).eval()
        self.max_size, self.warmup = max_size, warmup
        self.seg = seg  # object with .one(img) -> alpha, used for the first-frame mask
        self.person_only = person_only
        self.prior = None
        self.reset()

    def person_prior(self, img):
        """Coarse 'person + what is on the person' mask from RVM (human-trained: keeps a mic held/in front of
        the body, drops mic arms, chairs, shelves). Used to clip BiRefNet's salient-object mask."""
        import cv2
        if self.prior is None:
            self.prior = RVM('resnet50')
        self.prior.reset()
        for a, _ in self.prior.run([img] * 6):  # let the recurrent state settle on the still frame
            pass
        m = (a > 0.4).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        if n > 1:  # keep components bigger than 2% of the largest (drops stray blobs)
            big = st[1:, cv2.CC_STAT_AREA].max()
            m = np.isin(lab, [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] > 0.02 * big]).astype(np.uint8)
        r = max(5, img.shape[0] // 80)
        return cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))) > 0

    def reset(self):
        self.proc = self.IC(self.net, cfg=self.net.cfg, device=DEV)

    def first_mask(self, img):
        from matanyone2.utils.inference_utils import gen_dilate, gen_erosion
        if self.seg is None:
            self.seg = BiRefNet('ZhengPeng7/BiRefNet_HR-matting')
        a = self.seg.one(img)
        m = a > 0.5
        if self.person_only:
            m &= self.person_prior(img)
        m = (m * 255).astype(np.float32)
        m = gen_dilate(m, 10, 10)
        m = gen_erosion(m, 10, 10)
        return m

    @torch.inference_mode()
    def run(self, frames):
        first = True
        for img in frames:
            h, w = img.shape[:2]
            x = to_t(img)[0]
            nh, nw = h, w
            if self.max_size and min(h, w) > self.max_size:
                s = self.max_size / min(h, w)
                nh, nw = int(round(h * s)), int(round(w * s))
                x = F.interpolate(x[None], size=(nh, nw), mode='bilinear', antialias=True, align_corners=False)[0]
            if first:
                m = torch.from_numpy(self.first_mask(img)).float().to(DEV)
                if (nh, nw) != (h, w):
                    m = F.interpolate(m[None, None], size=(nh, nw), mode='nearest')[0, 0]
                self.proc.step(x, m, objects=[1])
                for _ in range(self.warmup):
                    out = self.proc.step(x, first_frame_pred=True)
                first = False
            else:
                out = self.proc.step(x)
            a = self.proc.output_prob_to_mask(out)
            if (nh, nw) != (h, w):
                a = F.interpolate(a[None, None], size=(h, w), mode='bilinear', align_corners=False)[0, 0]
            yield a.clamp(0, 1).float().cpu().numpy(), None


# ---------------------------------------------------------------- post-processing
def blur_fusion_fg(img, alpha, r1=90, r2=6):
    """Approximate fast foreground colour estimation (Forte & Pitie, ICIP 2021), run on the GPU.
    Removes the background colour that bleeds into soft edges (the light halo / dark fringe)."""
    I = to_t(img)
    A = torch.from_numpy(alpha).to(DEV)[None, None].float()

    def blur(x, r):  # separable box blur
        k = 2 * r + 1
        x = F.avg_pool2d(F.pad(x, (r, r, 0, 0), mode='replicate'), (1, k), stride=1)
        return F.avg_pool2d(F.pad(x, (0, 0, r, r), mode='replicate'), (k, 1), stride=1)

    def step(I, F_, B, A, r):
        bA = blur(A, r)
        bF = blur(F_ * A, r) / (bA + 1e-5)
        bB = blur(B * (1 - A), r) / ((1 - bA) + 1e-5)
        F_ = bF + A * (I - A * bF - (1 - A) * bB)
        return F_.clamp(0, 1), bB

    Fg, Bg = step(I, I, I, A, r1)
    Fg, _ = step(I, Fg, Bg, A, r2)
    return (Fg[0].permute(1, 2, 0).cpu().numpy() * 255 + .5).clip(0, 255).astype(np.uint8)


def temporal_smooth(alphas, imgs, sigma=0.035):
    """Edge-aware temporal filter: average alpha with its neighbours only where the picture did not change
    (kills edge shimmer on still hair/shoulders, leaves moving hands sharp). alphas/imgs: lists of 3 (prev, cur, next)."""
    a0, a1, a2 = alphas
    i0, i1, i2 = [im.astype(np.float32) / 255. for im in imgs]
    w0 = np.exp(-(np.abs(i1 - i0).mean(2) / sigma) ** 2)
    w2 = np.exp(-(np.abs(i1 - i2).mean(2) / sigma) ** 2)
    return (a1 + w0 * a0 + w2 * a2) / (1 + w0 + w2)


def clean_alpha(a, lo=0.015, hi=0.985):
    a = (a - lo) / (hi - lo)
    return np.clip(a, 0, 1)
