"""Write an unlit, nearest-filtered GLB from triangles, texel coordinates and one RGB atlas."""
import io
import json
import struct

import numpy as np
from PIL import Image

HEIGHT = .8165


def write(path, triangles, texels, atlas, tile_metres=.05):
    unit = tile_metres / 32
    p = np.stack([triangles[..., 0], triangles[..., 2] * HEIGHT, -triangles[..., 1]], -1) * unit
    uv = texels / [atlas.shape[1], atlas.shape[0]]
    table, index = np.unique(np.round(np.concatenate([p.reshape(-1, 3), uv.reshape(-1, 2)], 1), 7), axis=0, return_inverse=True)
    png = io.BytesIO()
    Image.fromarray(atlas).save(png, 'PNG')
    chunks = [table[:, :3].astype('<f4').tobytes(), table[:, 3:].astype('<f4').tobytes(), index.astype('<u4').tobytes(), png.getvalue()]
    views, blob = [], b''
    for c in chunks:
        views.append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(c)})
        blob += c + bytes(-len(c) % 4)
    accessors = [{'bufferView': 0, 'componentType': 5126, 'count': len(table), 'type': 'VEC3', 'min': table[:, :3].astype('<f4').min(0).tolist(), 'max': table[:, :3].astype('<f4').max(0).tolist()},
                 {'bufferView': 1, 'componentType': 5126, 'count': len(table), 'type': 'VEC2'},
                 {'bufferView': 2, 'componentType': 5125, 'count': index.size, 'type': 'SCALAR'}]
    doc = {'asset': {'version': '2.0', 'generator': 'rct-3d'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0}],
           'meshes': [{'primitives': [{'attributes': {'POSITION': 0, 'TEXCOORD_0': 1}, 'indices': 2, 'material': 0}]}], 'extensionsUsed': ['KHR_materials_unlit'],
           'materials': [{'doubleSided': True, 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicFactor': 0, 'roughnessFactor': 1}, 'extensions': {'KHR_materials_unlit': {}}}],
           'textures': [{'source': 0, 'sampler': 0}], 'samplers': [{'magFilter': 9728, 'minFilter': 9728, 'wrapS': 33071, 'wrapT': 33071}],
           'images': [{'bufferView': 3, 'mimeType': 'image/png'}], 'buffers': [{'byteLength': len(blob)}], 'bufferViews': views, 'accessors': accessors}
    head = json.dumps(doc).encode()
    head += b' ' * (-len(head) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(head) + len(blob)) + struct.pack('<II', len(head), 0x4E4F534A) + head + struct.pack('<II', len(blob), 0x004E4942) + blob)
