"""Small vectorised z-buffer rasteriser for the game's camera."""
import numpy as np


def camera(angle):
    """Rows mapping (x, y, z) to screen x, screen y, depth (bigger is nearer). angle in degrees; 90 = next game view."""
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    turn = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
    return np.array([[-1, 1, 0], [.5, .5, -1], [1, 1, 1]]) @ turn


def merge(items):
    names, V, F, UV, P, off = [], [], [], [], [], 0
    for k, (name, v, f, uv) in enumerate(items):
        names.append(name); V.append(v); F.append(f + off); UV.append(uv); P.append(np.full(len(f), k)); off += len(v)
    V, F = np.concatenate(V), np.concatenate(F)
    T = V[F] * [1, 1, .8165]
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    return names, V[F], np.concatenate(UV), np.concatenate(P), n


def render(tri, cam, size, origin, scale=1):
    """Return face index per pixel (-1 empty) and barycentrics. origin: pixel position of screen (0, 0)."""
    w, h = size
    S = tri @ cam.T
    X, Y, Z = S[..., 0] * scale + origin[0], S[..., 1] * scale + origin[1], S[..., 2]
    x0 = np.clip(np.ceil(X.min(1) - .5), 0, w).astype(int); x1 = np.clip(np.floor(X.max(1) - .5) + 1, 0, w).astype(int)
    y0 = np.clip(np.ceil(Y.min(1) - .5), 0, h).astype(int); y1 = np.clip(np.floor(Y.max(1) - .5) + 1, 0, h).astype(int)
    nx, ny = np.maximum(x1 - x0, 0), np.maximum(y1 - y0, 0)
    count = nx * ny
    f = np.repeat(np.arange(len(tri)), count)
    k = np.arange(len(f)) - np.repeat(np.cumsum(count) - count, count)
    px, py = x0[f] + k % np.maximum(nx[f], 1), y0[f] + k // np.maximum(nx[f], 1)
    ax, ay, bx, by, cx, cy = X[f, 0], Y[f, 0], X[f, 1], Y[f, 1], X[f, 2], Y[f, 2]
    D = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
    ok = np.abs(D) > 1e-9
    D = np.where(ok, D, 1)
    qx, qy = px + .5 - ax, py + .5 - ay
    b1 = (qx * (cy - ay) - (cx - ax) * qy) / D
    b2 = ((bx - ax) * qy - qx * (by - ay)) / D
    b0 = 1 - b1 - b2
    ok &= (b0 >= -1e-7) & (b1 >= -1e-7) & (b2 >= -1e-7)
    f, px, py, B = f[ok], px[ok], py[ok], np.stack([b0, b1, b2], -1)[ok]
    z = (Z[f] * B).sum(1)
    order = np.argsort(z, kind='stable')
    face = np.full((h, w), -1); bary = np.zeros((h, w, 3)); depth = np.full((h, w), -np.inf)
    face[py[order], px[order]] = f[order]; bary[py[order], px[order]] = B[order]; depth[py[order], px[order]] = z[order]
    return face, bary, depth
