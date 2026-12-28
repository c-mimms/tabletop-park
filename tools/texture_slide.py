"""Project sprite pixels onto the fitted slide, keeping colour and shade apart.

Each texel stores a palette ramp and a shade offset. Shade = offset + light(normal as seen by the camera),
which is how the sprites were drawn: their light stays fixed to the screen."""
import numpy as np
from scipy.ndimage import distance_transform_edt, uniform_filter

import raster
import rides
import slide_model
from fit_slide import GREY, ORIGIN, RED, SIZE, YELLOW, targets

ACCEPTS = {'tower': (RED, YELLOW), 'dome': (RED, YELLOW), 'brim': (RED, YELLOW), 'chute_outside': (RED, GREY),
           'chute_floor': (GREY,), 'chute_inside': (GREY,), 'chute_rim': (GREY,), 'chute_under': (RED,), 'bracket': (GREY,),
           'cage_panel': (GREY,), 'cage_floor': (GREY,), 'sign_face': (GREY, YELLOW), 'sign_top': (YELLOW,),
           'sign_side': (YELLOW,), 'sign_back': (YELLOW,)}
FLAT = {'sign_back': (YELLOW, 5), 'ledge': (GREY, 8), 'post': (GREY, 9), 'cage_bar': (GREY, 6), 'pole': (GREY, 8), 'ball': (GREY, 9), 'chute_rim': (GREY, 7), 'chute_under': (RED, 3)}


def indices(ride, d):
    px = np.zeros((256, 3), np.uint8)
    px[:, 0] = np.arange(256)
    im = rides.compose(ride.slide(d, surround=False), px, lambda k: np.arange(256, dtype=np.uint8), SIZE, ORIGIN)
    return np.where(im[..., 3] > 0, im[..., 0].astype(int), -1)


def split(index):
    """Palette index -> (group, shade 0..11). Other colours are matched to the nearest grey by the caller's table."""
    group = np.where((index >= 243) & (index < 255), RED, np.where((index >= 202) & (index < 214), YELLOW, GREY))
    shade = np.where(group == RED, index - 243, np.where(group == YELLOW, index - 202, np.clip(index - 10, 0, 11)))
    return group, shade


def features(n):
    x, y, z = n[..., 0], n[..., 1], n[..., 2]
    return np.stack([np.ones_like(x), x, y, z, x * x, x * y, x * z, y * y, y * z], -1)


def view_normals(n, angle):
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    return np.stack([c * n[..., 0] + s * n[..., 1], -s * n[..., 0] + c * n[..., 1], n[..., 2]], -1)


def view_direction(angle):
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    v = np.array([1, 1, 2 * .5 ** .5 / 3 ** .5])
    v /= np.linalg.norm(v)
    return np.array([c * v[0] - s * v[1], s * v[0] + c * v[1], v[2]])


def settle(group, offset, known):
    """Give texels that match fewer than two of their eight neighbours the value of the commonest neighbour."""
    count = {g: sum(np.roll((group == g) & known, (a, b), (0, 1)).astype(int) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b)
             for g in (RED, YELLOW, GREY)}
    stack = np.stack([count[g] for g in (RED, YELLOW, GREY)])
    lonely = known & (np.take_along_axis(stack, np.maximum(group - 1, 0)[None], 0)[0] < 3)
    common = stack.argmax(0) + 1
    return np.where(lonely, common, group), np.where(lonely, 0, offset)


def vote(group, offset, known, repeats, columns=slice(None)):
    """Replace every repeat of a pattern by the commonest colour and the median shade across all its repeats."""
    H, W = group.shape
    G, O, K = (a.reshape(H, repeats, W // repeats)[:, columns] for a in (group, offset, known))
    count = np.stack([((G == g) & K).sum(1) for g in (RED, YELLOW, GREY)])
    best = count.argmax(0) + 1
    shade = np.ma.median(np.ma.array(O, mask=~((G == best[:, None]) & K)), axis=1).filled(0)
    G[:], O[:] = best[:, None], shade[:, None]
    return count.sum(0) > 0


def fill_by_repeat(group, offset, known, repeats):
    """Fill unseen texels from the same place in the nearest repeat that a sprite does show."""
    step = group.shape[1] // repeats
    for k in sorted(range(1, repeats), key=lambda k: min(k, repeats - k)):
        g, o, s = (np.roll(a, k * step, 1) for a in (group, offset, known))
        take = ~known & s & (g != GREY)
        group[take], offset[take] = g[take], o[take]
        known = known | take
    return known


def drop_long_grey(group, offset, longest=2):
    """The chute wall has thin grey joints. Longer grey runs are spill from the rim."""
    for g, o in zip(group, offset):
        edges = np.flatnonzero(np.diff(np.concatenate([[0], (g == GREY).astype(int), [0]])))
        for a, b in zip(edges[::2], edges[1::2]):
            if b - a > longest:
                g[a:b], o[a:b] = RED, 0


class Slide:
    def __init__(self, originals, params, views=(0, 1, 2, 3)):
        self.ride = rides.Rides(originals)
        self.items, self.params = slide_model.build(**params)
        self.names, self.tri, self.uv, self.part, self.normal = raster.merge(self.items)
        self.base = [n.split(':')[0] for n in self.names]
        self.views = views
        self.images = {d: indices(self.ride, d) for d in range(4)}
        self.fit_light()
        self.bake()

    def fit_light(self):
        self.light = {}
        rows = {RED: [], YELLOW: [], GREY: []}
        self.seen = {}
        for d in self.views:
            face, _, depth = raster.render(self.tri, raster.camera(90 * d), SIZE, (ORIGIN[0] + .5, ORIGIN[1]))
            self.seen[d] = face, depth
            ok = (face >= 0) & (self.images[d] >= 0)
            group, shade = split(self.images[d])
            n = view_normals(self.normal, 90 * d)
            for g in rows:
                parts = [k for k, b in enumerate(self.base) if b in (('chute_inside', 'chute_floor') if g == GREY else ('tower', 'dome', 'brim', 'chute_outside'))]
                m = ok & (group == g) & np.isin(self.part[np.maximum(face, 0)], parts)
                rows[g].append((features(n[face[m]]), shade[m]))
        for g, r in rows.items():
            A, b = np.concatenate([x for x, _ in r]), np.concatenate([y for _, y in r])
            A2 = np.vstack([A, np.eye(9) * 2])
            self.light[g] = np.linalg.lstsq(A2, np.concatenate([b, [b.mean() * 2] + [0] * 8]), rcond=None)[0]
            left = b - A @ self.light[g]
            print(f'light group {g}: {len(b)} pixels, shade spread {b.std():.2f} steps before, {left.std():.2f} after removing light')

    def bake(self):
        self.tex = []
        for k, name in enumerate(self.base):
            faces = np.nonzero(self.part == k)[0]
            uv = self.uv[faces]
            lo = uv.reshape(-1, 2).min(0)
            size = np.maximum(np.ceil(uv.reshape(-1, 2).max(0) - lo - 1e-6), 1).astype(int)
            self.uv[faces] = uv - lo
            if name in FLAT:
                self.tex.append((np.full((1, 1), FLAT[name][0]), np.full((1, 1), FLAT[name][1]), True))
                self.uv[faces] = .5
                continue
            flat = np.concatenate([uv - lo, np.zeros((*uv.shape[:2], 1))], -1)
            f, b, _ = raster.render(flat, np.eye(3), tuple(size), (0, 0))
            hole = f < 0
            f = np.where(hole, 0, f)
            pos = (self.tri[faces][f] * b[..., None]).sum(-2)
            nrm = self.normal[faces][f]
            group, offset, best = np.zeros(f.shape, int), np.zeros(f.shape), np.zeros(f.shape)
            samples = []
            for d in self.views:
                q = pos @ raster.camera(90 * d).T
                px, py = np.floor(q[..., 0] + ORIGIN[0] + .5).astype(int), np.floor(q[..., 1] + ORIGIN[1]).astype(int)
                inside = (px >= 0) & (py >= 0) & (px < SIZE[0]) & (py < SIZE[1])
                px, py = np.where(inside, px, 0), np.where(inside, py, 0)
                face, depth = self.seen[d]
                same = np.where(face >= 0, self.part[np.maximum(face, 0)], -1) == k
                interior = uniform_filter(same.astype(float), 3)
                visible = inside & ~hole & (depth[py, px] < q[..., 2] + 2.5) & same[py, px] & (self.images[d][py, px] >= 0)
                g, s = split(self.images[d])
                g, s = g[py, px], s[py, px]
                allow = np.isin(g, ACCEPTS[name]) if name in ACCEPTS else np.ones(g.shape, bool)
                if name == 'tower':
                    allow |= (pos[..., 2] < self.params['sign_z0']) & (np.abs(pos[..., 1] + 2) < 9) & (pos[..., 0] < 0)
                w = np.where(visible & allow, np.clip(nrm @ view_direction(90 * d), 0, 1) * interior[py, px] ** 2, 0)
                take = w > np.maximum(best, .02)
                lit = np.zeros(g.shape)
                for gg in self.light:
                    lit = np.where(g == gg, features(view_normals(nrm, 90 * d)) @ self.light[gg], lit)
                group[take], offset[take], best[take] = g[take], (s - lit)[take], w[take]
                samples.append((g, s - lit, w))
            for g, o, w in samples:
                calmer = (g == group) & (w > .5 * best) & (w > .02) & (np.abs(o) < np.abs(offset))
                offset[calmer] = o[calmer]
            known = best > 0
            if name in ('tower', 'dome'):
                group, offset = settle(group, offset, known)
            if name == 'tower':
                offset = np.where(group == GREY, offset, np.clip(offset, -1, 1.5))
                seen = known.copy()
                known = fill_by_repeat(group, offset, known, 8)
            elif name in ('dome', 'brim'):
                vote(group, offset, known, 6)
                seen, known = known, np.ones_like(known)
            elif name == 'cabin':
                vote(group, offset, known, 12, slice(2, None))
                group[:, :16], offset[:, :16] = GREY, -2
                seen, known = known, np.ones_like(known)
            else:
                seen = known
            if name in ('chute_floor', 'chute_inside'):
                offset = np.clip(offset, -1, 1)
            if not known.any():
                group[:], offset[:] = (ACCEPTS.get(name, (GREY,))[0]), 0
            elif not known.all():
                wrap = name in ('tower', 'dome', 'brim', 'cabin')
                W = known.shape[1]
                pad = np.tile(known, (1, 3)) if wrap else known
                i = distance_transform_edt(~pad, sampling=(1, 2.5) if name == 'tower' else (1, 1), return_distances=False, return_indices=True)
                if wrap:
                    i = i[:, :, W:2 * W]
                group, offset = group[i[0], i[1] % W], offset[i[0], i[1] % W]
            if name == 'chute_outside':
                drop_long_grey(group, offset)
            self.tex.append((group, offset, False))
            if name in ('tower', 'dome', 'cabin', 'chute_outside', 'sign_face'):
                print(f'{self.names[k]}: {seen.mean():.0%} of {known.size} texels come straight from a sprite')

    def ramps(self):
        return {RED: self.ride.palette[self.ride.table(rides.BRIGHT_RED, rides.YELLOW)][243:255],
                YELLOW: self.ride.palette[self.ride.table(rides.BRIGHT_RED, rides.YELLOW)][202:214],
                GREY: self.ride.palette[10:22]}

    def render(self, angle, size=SIZE, origin=ORIGIN, scale=1):
        """Draw with the sprites' own screen-fixed light, snapped to the game's palette."""
        face, bary, _ = raster.render(self.tri, raster.camera(angle), size, (origin[0] + .5 * scale, origin[1]), scale)
        out = np.zeros((*face.shape, 4), np.uint8)
        y, x = np.nonzero(face >= 0)
        f = face[y, x]
        uv = (self.uv[f] * bary[y, x][..., None]).sum(1)
        n = features(view_normals(self.normal[f], angle))
        ramps = self.ramps()
        for k in np.unique(self.part[f]):
            m = self.part[f] == k
            group, offset, flat = self.tex[k]
            tx = np.clip(uv[m].astype(int), 0, np.array(group.shape)[::-1] - 1)
            g, s = group[tx[:, 1], tx[:, 0]], offset[tx[:, 1], tx[:, 0]]
            for gg, ramp in ramps.items():
                lit = 0 if flat else n[m] @ self.light[gg]
                rgb = ramp[np.clip(np.round(s + lit), 0, 11).astype(int)]
                pick = g == gg
                out[y[m][pick], x[m][pick], :3] = rgb[pick]
        out[y, x, 3] = 255
        return out

    def export(self, path, tile_metres=.05):
        """Write a GLB with an unlit, nearest-filtered texture. Light is the sprites' light averaged over all directions."""
        import io, json, struct
        from PIL import Image
        ramps, tiles = self.ramps(), []
        turns = np.arange(0, 360, 15)
        uv = np.zeros((len(self.tri), 3, 2))
        for k, (group, offset, flat) in enumerate(self.tex):
            faces = np.nonzero(self.part == k)[0]
            normals, which = np.unique(np.round(self.normal[faces], 4), axis=0, return_inverse=True)
            H, W = group.shape
            fuv = np.concatenate([self.uv[faces], np.zeros((len(faces), 3, 1))], -1)
            if flat:
                n = np.zeros((1, 1), int)
            else:
                f = raster.render(fuv, np.eye(3), (W, H), (0, 0))[0]
                if (f < 0).any() and (f >= 0).any():
                    i = distance_transform_edt(f < 0, return_distances=False, return_indices=True)
                    f = f[i[0], i[1]]
                n = which.reshape(-1)[np.maximum(f, 0)]
            rgb = np.zeros((H, W, 3), np.uint8)
            for g, ramp in ramps.items():
                lit = 0 if flat else np.mean([features(view_normals(normals, a)) @ self.light[g] for a in turns], 0)[n]
                shade = np.clip(np.round(offset + lit), 0, 11).astype(int)
                rgb[group == g] = ramp[shade][group == g]
            tiles.append((k, np.pad(rgb, ((1, 1), (1, 1), (0, 0)), 'edge')))
        width = max(256, max(t.shape[1] for _, t in tiles))
        place, x, y, row = {}, 0, 0, 0
        for k, t in sorted(tiles, key=lambda q: -q[1].shape[0]):
            if x + t.shape[1] > width:
                x, y, row = 0, y + row, 0
            place[k] = x, y
            x, row = x + t.shape[1], max(row, t.shape[0])
        atlas = np.zeros((y + row, width, 3), np.uint8)
        for k, t in tiles:
            x, y = place[k]
            atlas[y:y + t.shape[0], x:x + t.shape[1]] = t
            m = self.part == k
            uv[m] = (self.uv[m] + [x + 1, y + 1]) / [width, atlas.shape[0]]
        unit = tile_metres / 32
        pos = np.stack([self.tri[..., 0], self.tri[..., 2] * .8165, -self.tri[..., 1]], -1).reshape(-1, 3) * unit
        table, index = np.unique(np.round(np.concatenate([pos, uv.reshape(-1, 2)], 1), 7), axis=0, return_inverse=True)
        png = io.BytesIO()
        Image.fromarray(atlas).save(png, 'PNG')
        chunks = [table[:, :3].astype('<f4').tobytes(), table[:, 3:].astype('<f4').tobytes(), index.reshape(-1).astype('<u4').tobytes(), png.getvalue()]
        views, blob = [], b''
        for c in chunks:
            views.append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(c)})
            blob += c + bytes(-len(c) % 4)
        lo, hi = table[:, :3].astype('<f4').min(0).tolist(), table[:, :3].astype('<f4').max(0).tolist()
        doc = {'asset': {'version': '2.0', 'generator': 'rct-3d'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0, 'name': 'spiral_slide'}],
               'meshes': [{'primitives': [{'attributes': {'POSITION': 0, 'TEXCOORD_0': 1}, 'indices': 2, 'material': 0}]}],
               'extensionsUsed': ['KHR_materials_unlit'],
               'materials': [{'doubleSided': True, 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicFactor': 0, 'roughnessFactor': 1}, 'extensions': {'KHR_materials_unlit': {}}}],
               'textures': [{'source': 0, 'sampler': 0}], 'samplers': [{'magFilter': 9728, 'minFilter': 9728, 'wrapS': 33071, 'wrapT': 33071}],
               'images': [{'bufferView': 3, 'mimeType': 'image/png'}], 'buffers': [{'byteLength': len(blob)}], 'bufferViews': views,
               'accessors': [{'bufferView': 0, 'componentType': 5126, 'count': len(table), 'type': 'VEC3', 'min': lo, 'max': hi},
                             {'bufferView': 1, 'componentType': 5126, 'count': len(table), 'type': 'VEC2'},
                             {'bufferView': 2, 'componentType': 5125, 'count': index.size, 'type': 'SCALAR'}]}
        head = json.dumps(doc).encode()
        head += b' ' * (-len(head) % 4)
        with open(path, 'wb') as f:
            f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(head) + len(blob)))
            f.write(struct.pack('<II', len(head), 0x4E4F534A) + head + struct.pack('<II', len(blob), 0x004E4942) + blob)
        return len(self.tri), atlas.shape, [round((b - a) * 100, 1) for a, b in zip(lo, hi)]
