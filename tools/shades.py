"""Palette ranges: every colour index as a 12-step range plus a shade, so light and colour can be handled apart."""
import numpy as np

STARTS = np.array([*range(10, 226, 12), 243])


def split(index):
    """Return (range number + 1, shade) per pixel. Range 0 means transparent; indices outside the ranges snap to the nearest."""
    k = np.clip((index.astype(int) - 10) // 12, 0, 17)
    k = np.where(index >= 237, 18, k)
    return np.where(index > 0, k + 1, 0), np.clip(index.astype(int) - STARTS[k], 0, 11)


def join(group, shade):
    return np.where(group > 0, STARTS[np.maximum(group, 1) - 1] + np.clip(np.round(shade), 0, 11).astype(int), 0)
