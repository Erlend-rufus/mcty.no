/*
 * Inngangen til three.js-pakken som 3D-viseren bruker (assets/3d/vendor/three-viser.min.js).
 * Bare det viseren og tilleggene faktisk bruker står her. Trengs flere symboler, legges de
 * til her og pakken bygges på nytt med bygg.sh i samme mappe.
 */
export {
  /* Kjerne, slik viser.js har brukt den siden fase 2 */
  Scene, PerspectiveCamera, WebGLRenderer, Color, HemisphereLight, DirectionalLight,
  Vector3, Box3, Spherical, MeshBasicMaterial, DoubleSide, Raycaster, Vector2, REVISION,
  /* Fase C: egne nett, instanser og utvelgelse */
  Mesh, InstancedMesh, BufferGeometry, BufferAttribute, Matrix4, Quaternion, Vector4, Frustum, Sphere,
  /* Fase C: teksturer og lys fra himmelen */
  TextureLoader, CanvasTexture, PMREMGenerator, MeshStandardMaterial,
  RepeatWrapping, ClampToEdgeWrapping, SRGBColorSpace, NoColorSpace, EquirectangularReflectionMapping,
  LinearFilter, LinearMipmapLinearFilter, NeutralToneMapping, PCFSoftShadowMap,
  /* Fase J: jevne flater i «Mål og planløsning» (viser-inne.js) */
  MeshLambertMaterial,
} from 'three';
export { OrbitControls } from 'three/addons/controls/OrbitControls.js';
export { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
export { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
export { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
