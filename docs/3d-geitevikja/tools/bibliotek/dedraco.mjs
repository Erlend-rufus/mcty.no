// Pakker ut Draco og fjerner _AO (Blender 5.3 leser ikke attributtet). Geometrien er urørt.
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import draco3d from 'draco3dgltf';
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'draco3d.decoder': await draco3d.createDecoderModule()});
const doc = await io.read(process.argv[2]);
for (const e of doc.getRoot().listExtensionsUsed()) if (e.extensionName==='KHR_draco_mesh_compression') e.dispose();
for (const m of doc.getRoot().listMeshes()) for (const p of m.listPrimitives()) if (p.getAttribute('_AO')) p.setAttribute('_AO', null);
await io.write(process.argv[3], doc);
