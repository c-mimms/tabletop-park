"""Project sprite pixels onto the fitted Ferris wheel, keeping colour and shade apart, then draw it or export an animated GLB.

Each part has one colour range. Each texel stores a shade offset: the median, over every rotation step and all 16 copies that
show it, of the sprite's shade minus the light for that direction. Texels of moving parts seen fewer than ENOUGH times copy a
neighbour. The support legs show only once per view, so their shades are smoothed along the leg to remove stair-step streaks. The light stays fixed to the screen, as in the sprites."""
import io
import json
import struct

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, median_filter

import raster
import rides
import wheel_model
from fit_wheel import GREY, ORIGIN, RED, SIZE, YELLOW, group_of, indices
from texture_slide import features, view_direction, view_normals
from wheel_model import COPIES, STEPS, Z, is_support

SUPPORT = 4
ENOUGH = 12
FIRST = {YELLOW: 243, RED: 202, GREY: 10, SUPPORT: 243}


class Wheel:
    def __init__(self, originals, params, views=(0, 1, 2, 3)):
        self.ride = rides.Rides(originals)
        self.items, self.p = wheel_model.build(**params)
        self.group = np.array([SUPPORT if is_support(i[0]) else group_of(i[0]) for i in self.items])
        self.normals = []
        for _, v, f, _, _ in self.items:
            t = v[f]
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            self.normals.append(n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9))
        self.shots = [(d, f) for d in views for f in range(STEPS)]
        self.look()
        self.fit_light()
        self.bake()

    def world_normals(self, part, copy, src, frame):
        out = np.zeros((len(part), 3))
        for k in np.unique(part):
            for c in np.unique(copy[part == k]):
                m = (part == k) & (copy == c)
                out[m] = wheel_model.place(self.normals[k][src[m]], self.items[k][4], c, frame, self.p, points=False)
        return out

    def scene(self, angle, frame, size, origin, scale=1, only=None):
        items = self.items
        tri, part, copy, src = wheel_model.assemble(items, self.p, frame)
        if only is not None:
            keep = only[part]
            tri, part, copy, src = tri[keep], part[keep], copy[keep], src[keep]
        return (part, copy, src, *raster.render(tri, raster.camera(angle), size, (origin[0] + .5 * scale, origin[1]), scale))

    def look(self):
        """Match every sprite pixel to the face that made it. Wheel and supports are matched apart, as they are separate sprites."""
        support = np.array([is_support(i[0]) for i in self.items])
        self.seen = []
        for d, f in self.shots:
            for kind, only in (('wheel', ~support), ('support', support)):
                if kind == 'support' and f:
                    continue
                part, copy, src, face, _, depth = self.scene(90 * d, f, SIZE, ORIGIN, only=only)
                i = indices(self.ride, d, f, kind)
                hit = np.maximum(face, 0)
                first = np.vectorize(FIRST.get)(self.group[part[hit]])
                shade = i - first
                ok = (face >= 0) & (i > 0) & (shade >= 0) & (shade < 12)
                normal = self.world_normals(part, copy, src, f)
                self.seen.append((d, f, only, np.where(face >= 0, part[hit], -1), np.where(face >= 0, copy[hit], -1), depth, shade, ok, normal[hit]))

    def fit_light(self):
        self.light = {}
        for g in FIRST:
            A, b = [], []
            for d, _, _, part, _, _, shade, ok, normal in self.seen:
                m = ok & (self.group[np.maximum(part, 0)] == g)
                A.append(features(view_normals(normal[m], 90 * d))); b.append(shade[m])
            A, b = np.concatenate(A), np.concatenate(b)
            fit = np.linalg.lstsq(np.vstack([A, np.eye(9) * 2]), np.concatenate([b, [b.mean() * 2] + [0] * 8]), rcond=None)[0]
            self.light[g] = fit
            print(f'light group {g}: {len(b)} pixels, shade spread {b.std():.2f} steps before, {(b - A @ fit).std():.2f} after removing light')

    def bake(self):
        self.uv, self.tex, covered = [], [], []
        for k, (name, v, faces, uv, moves) in enumerate(self.items):
            lo = uv.reshape(-1, 2).min(0)
            size = np.maximum(np.ceil(uv.reshape(-1, 2).max(0) - lo - 1e-6), 1).astype(int)
            uv = uv - lo
            self.uv.append(uv)
            f, b, _ = raster.render(np.concatenate([uv, np.zeros((*uv.shape[:2], 1))], -1), np.eye(3), tuple(size), (0, 0))
            hole = f < 0
            f = np.maximum(f, 0)
            pos, nrm = (v[faces][f] * b[..., None]).sum(-2), self.normals[k][f]
            g, stack = self.group[k], []
            for d, frame, only, part, copy, depth, shade, ok, _ in self.seen:
                if not only[k]:
                    continue
                for c in range(1 if moves == 'still' else COPIES):
                    q = (wheel_model.place(pos, moves, c, frame, self.p) * [1, 1, 1 / Z] + [0, 0, self.p['hub']]) @ raster.camera(90 * d).T
                    n = wheel_model.place(nrm, moves, c, frame, self.p, points=False)
                    x, y = np.floor(q[..., 0] + ORIGIN[0] + .5).astype(int), np.floor(q[..., 1] + ORIGIN[1]).astype(int)
                    show = ~hole & ok[y, x] & (part[y, x] == k) & (copy[y, x] == c) & (depth[y, x] < q[..., 2] + 1.5) & (n @ view_direction(90 * d) > .2)
                    stack.append(np.where(show, shade[y, x] - features(view_normals(n, 90 * d)) @ self.light[g], np.nan))
            stack = np.array(stack)
            count = (~np.isnan(stack)).sum(0)
            seen = count >= (1 if moves == 'still' else min(ENOUGH, max(count.max(), 1)))
            offset = np.zeros(hole.shape)
            if seen.any():
                offset[seen] = np.nanmedian(stack[:, seen], 0)
                i = distance_transform_edt(~seen, return_distances=False, return_indices=True)
                offset = offset[i[0], i[1]]
            if name.startswith('leg'):
                offset = median_filter(offset, (15, 1) if offset.shape[0] > offset.shape[1] else (1, 15), mode='nearest')
            self.tex.append(offset)
            covered.append((name, seen[~hole].mean()))
        never = [n for n, c in covered if c == 0]
        print(f'texels measured from sprites: {np.mean([c for _, c in covered]):.0%} on average; parts never seen: {never}')

    def ramps(self, support=rides.GREY):
        wheel = self.ride.palette[self.ride.table(rides.YELLOW, rides.BORDEAUX_RED)]
        return {YELLOW: wheel[243:255], RED: wheel[202:214], GREY: self.ride.palette[10:22],
                SUPPORT: self.ride.palette[self.ride.table(support, support)][243:255]}

    def real(self, d, frame=0):
        wheel, support = self.ride.table(rides.YELLOW, rides.BORDEAUX_RED), self.ride.table(rides.GREY, rides.GREY)
        return rides.compose(self.ride.wheel(d, frame, (), False), self.ride.palette, lambda k: support if k == 'support' else wheel, SIZE, ORIGIN)

    def render(self, angle, frame=0, size=SIZE, origin=ORIGIN, scale=1):
        part, copy, src, face, bary, _ = self.scene(angle, frame, size, origin, scale)
        out = np.zeros((*face.shape, 4), np.uint8)
        y, x = np.nonzero(face >= 0)
        f, b, ramps = face[y, x], bary[y, x], self.ramps()
        light = features(view_normals(self.world_normals(part, copy, src, frame), angle))[f]
        for k in np.unique(part[f]):
            m = part[f] == k
            uv = (self.uv[k][src[f[m]]] * b[m][..., None]).sum(1).astype(int)
            tex, g = self.tex[k], self.group[k]
            uv = np.clip(uv, 0, np.array(tex.shape)[::-1] - 1)
            shade = tex[uv[:, 1], uv[:, 0]] + light[m] @ self.light[g]
            out[y[m], x[m], :3] = ramps[g][np.clip(np.round(shade), 0, 11).astype(int), :3]
        out[y, x, 3] = 255
        return out

    def export(self, path, tile_metres=.05, seconds=9.6):
        """GLB with an unlit, nearest-filtered texture and a looping turn. Light is averaged over every direction a part can be seen from. One turn takes
        9.6 seconds, as in the game: 128 steps of 3 ticks at 40 ticks a second."""
        ramps, turns, tiles = self.ramps(), np.arange(0, 360, 15), []
        for k, (_, _, _, _, moves) in enumerate(self.items):
            tex, uv, g = self.tex[k], self.uv[k], self.group[k]
            f = raster.render(np.concatenate([uv, np.zeros((*uv.shape[:2], 1))], -1), np.eye(3), tex.shape[::-1], (0, 0))[0]
            if (f < 0).any():
                i = distance_transform_edt(f < 0, return_distances=False, return_indices=True)
                f = f[i[0], i[1]]
            lit = []
            for c in range(COPIES if moves == 'spin' else 1):
                n = wheel_model.place(self.normals[k], moves, c, 0, self.p, points=False)
                for a in turns:
                    lit.append(np.where(n @ view_direction(a) > 0, features(view_normals(n, a)) @ self.light[g], np.nan))
            lit = np.array(lit)
            lit = np.where(np.isnan(lit).all(0), 0, np.nanmean(np.where(np.isnan(lit).all(0), 0, lit), 0))
            tiles.append(np.pad(ramps[g][np.clip(np.round(tex + lit[f]), 0, 11).astype(int), :3], ((1, 1), (1, 1), (0, 0)), 'edge'))
        width, x, y, row, place = 128, 0, 0, 0, {}
        for k in sorted(range(len(tiles)), key=lambda k: -tiles[k].shape[0]):
            h, w = tiles[k].shape[:2]
            if x + w > width:
                x, y, row = 0, y + row, 0
            place[k] = x, y
            x, row = x + w, max(row, h)
        atlas = np.zeros((y + row, width, 3), np.uint8)
        for k, (x, y) in place.items():
            h, w = tiles[k].shape[:2]
            atlas[y:y + h, x:x + w] = tiles[k]
        unit = tile_metres / 32
        gl = lambda v: np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1) * unit
        meshes = {}
        for moves in ('still', 'spin', 'seat'):
            P, U = [], []
            for k, (_, v, f, _, m) in enumerate(self.items):
                if m != moves:
                    continue
                for c in range(COPIES if moves == 'spin' else 1):
                    P.append(gl(wheel_model.place(v, moves, c, 0, self.p) if moves == 'spin' else v)[f].reshape(-1, 3))
                    U.append(((self.uv[k] + np.array(place[k]) + 1) / [width, atlas.shape[0]]).reshape(-1, 2))
            table, index = np.unique(np.round(np.concatenate([np.concatenate(P), np.concatenate(U)], 1), 7), axis=0, return_inverse=True)
            meshes[moves] = table, index.reshape(-1)
        blob, views, accessors = bytearray(), [], []

        def store(data, kind, component, bounds=False):
            raw = data.tobytes()
            views.append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(raw)})
            blob.extend(raw + bytes(-len(raw) % 4))
            a = {'bufferView': len(views) - 1, 'componentType': component, 'count': len(data), 'type': kind}
            if bounds:
                a |= {'min': np.atleast_1d(data.min(0)).tolist(), 'max': np.atleast_1d(data.max(0)).tolist()}
            accessors.append(a)
            return len(accessors) - 1

        gltf_meshes = [{'name': m, 'primitives': [{'attributes': {'POSITION': store(t[:, :3].astype('<f4'), 'VEC3', 5126, True), 'TEXCOORD_0': store(t[:, 3:].astype('<f4'), 'VEC2', 5126)},
                                                   'indices': store(i.astype('<u4'), 'SCALAR', 5125), 'material': 0}]} for m, (t, i) in meshes.items()]
        hub = [0, self.p['hub'] * Z * unit, 0]
        nodes = [{'name': 'ferris_wheel', 'children': [1, 2]}, {'name': 'supports', 'mesh': 0, 'translation': hub},
                 {'name': 'wheel', 'mesh': 1, 'translation': hub, 'children': list(range(3, 3 + COPIES))}]
        for c in range(COPIES):
            a, r = wheel_model.turn(c, 0), self.p['rim_r'] * unit
            nodes.append({'name': f'seat_{c + 1:02d}', 'mesh': 2, 'translation': [float(r * np.cos(a)), float(r * np.sin(a)), 0]})
        a = np.arange(9) * np.pi / 8
        spin = np.stack([0 * a, 0 * a, -np.sin(a), np.cos(a)], -1).astype('<f4')
        level = (spin * [-1, -1, -1, 1]).astype('<f4')
        time = store(np.linspace(0, seconds, 9).astype('<f4'), 'SCALAR', 5126, True)
        samplers = [{'input': time, 'output': store(q, 'VEC4', 5126), 'interpolation': 'LINEAR'} for q in (spin, level)]
        channels = [{'sampler': int(n > 2), 'target': {'node': n, 'path': 'rotation'}} for n in range(2, 3 + COPIES)]
        png = io.BytesIO()
        Image.fromarray(atlas).save(png, 'PNG')
        views.append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(png.getvalue())})
        blob.extend(png.getvalue() + bytes(-len(png.getvalue()) % 4))
        doc = {'asset': {'version': '2.0', 'generator': 'rct-3d'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': nodes, 'meshes': gltf_meshes,
               'animations': [{'name': 'turn', 'channels': channels, 'samplers': samplers}], 'extensionsUsed': ['KHR_materials_unlit'],
               'materials': [{'doubleSided': True, 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicFactor': 0, 'roughnessFactor': 1}, 'extensions': {'KHR_materials_unlit': {}}}],
               'textures': [{'source': 0, 'sampler': 0}], 'samplers': [{'magFilter': 9728, 'minFilter': 9728, 'wrapS': 33071, 'wrapT': 33071}],
               'images': [{'bufferView': len(views) - 1, 'mimeType': 'image/png'}], 'buffers': [{'byteLength': len(blob)}], 'bufferViews': views, 'accessors': accessors}
        head = json.dumps(doc).encode()
        head += b' ' * (-len(head) % 4)
        with open(path, 'wb') as f:
            f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(head) + len(blob)))
            f.write(struct.pack('<II', len(head), 0x4E4F534A) + head + struct.pack('<II', len(blob), 0x004E4942) + bytes(blob))
        drawn = sum(len(meshes[m][1]) // 3 * n for m, n in (('still', 1), ('spin', 1), ('seat', COPIES)))
        return drawn, atlas.shape
