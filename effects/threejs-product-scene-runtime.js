import * as THREE from 'three';

const renderCanvas = document.getElementById('cf-product-webgl');
if (!renderCanvas) throw new Error('Three.js product scene canvas is missing');

const width = renderCanvas.width;
const height = renderCanvas.height;
const renderer = new THREE.WebGLRenderer({
  canvas: renderCanvas,
  alpha: true,
  antialias: true,
  preserveDrawingBuffer: true,
  powerPreference: 'high-performance',
});
renderer.setPixelRatio(1);
renderer.setSize(width, height, false);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.15;
renderer.setClearColor(0x000000, 0);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(36, width / height, 0.1, 80);
camera.position.set(0, 0, 12.5);
camera.lookAt(0, 0, 0);

scene.add(new THREE.HemisphereLight(0xf1fbff, 0x15242a, 2.15));
const keyLight = new THREE.DirectionalLight(0xffffff, 4.2);
keyLight.position.set(-4, 6, 8);
scene.add(keyLight);
const cyanRim = new THREE.PointLight(0x61e9ff, 115, 14, 2);
cyanRim.position.set(3.8, 2.8, -2.4);
scene.add(cyanRim);
const limeRim = new THREE.PointLight(0xcaff62, 62, 10, 2);
limeRim.position.set(-3.4, -1.4, 3.8);
scene.add(limeRim);

const cameraProduct = new THREE.Group();
cameraProduct.scale.setScalar(0.82);
scene.add(cameraProduct);

const bodyMaterial = new THREE.MeshPhysicalMaterial({
  color: 0x183038,
  metalness: 0.72,
  roughness: 0.28,
  clearcoat: 0.82,
  clearcoatRoughness: 0.18,
});
const darkMaterial = new THREE.MeshPhysicalMaterial({
  color: 0x071216,
  metalness: 0.35,
  roughness: 0.18,
  clearcoat: 1,
  clearcoatRoughness: 0.1,
});
const metalMaterial = new THREE.MeshStandardMaterial({ color: 0xb7c8c8, metalness: 0.9, roughness: 0.22 });
const glassMaterial = new THREE.MeshPhysicalMaterial({
  color: 0x54d8f3,
  metalness: 0.55,
  roughness: 0.12,
  transmission: 0.08,
  emissive: 0x0b5260,
  emissiveIntensity: 0.45,
});
const limeMaterial = new THREE.MeshStandardMaterial({
  color: 0xcaff62,
  metalness: 0.48,
  roughness: 0.3,
  emissive: 0x465c12,
  emissiveIntensity: 0.35,
});

function addBox(parent, size, position, material, bevelColor = null) {
  const geometry = new THREE.BoxGeometry(...size);
  const mesh = new THREE.Mesh(geometry, material);
  mesh.position.set(...position);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  parent.add(mesh);
  if (bevelColor !== null) {
    const edges = new THREE.LineSegments(
      new THREE.EdgesGeometry(geometry),
      new THREE.LineBasicMaterial({ color: bevelColor, transparent: true, opacity: 0.72 }),
    );
    edges.position.copy(mesh.position);
    parent.add(edges);
  }
  return mesh;
}

addBox(cameraProduct, [3.25, 1.92, 0.54], [0, 0, 0], bodyMaterial, 0x8ad9e6);
addBox(cameraProduct, [1.45, 1.2, 0.07], [-0.52, 0.03, 0.31], darkMaterial, 0x61e9ff);
addBox(cameraProduct, [0.78, 0.18, 0.035], [-0.52, -0.27, 0.36], limeMaterial);

const lensAssembly = new THREE.Group();
lensAssembly.position.set(0.9, 0.02, 0.34);
cameraProduct.add(lensAssembly);
const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.49, 0.43, 0.7, 48), bodyMaterial);
barrel.rotation.x = Math.PI / 2;
lensAssembly.add(barrel);
const outerRing = new THREE.Mesh(new THREE.TorusGeometry(0.45, 0.075, 12, 56), metalMaterial);
outerRing.position.z = 0.38;
lensAssembly.add(outerRing);
const lensGlass = new THREE.Mesh(new THREE.CircleGeometry(0.35, 56), glassMaterial);
lensGlass.position.z = 0.395;
lensAssembly.add(lensGlass);
const innerRing = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.026, 8, 48), limeMaterial);
innerRing.position.z = 0.407;
lensAssembly.add(innerRing);

const viewfinder = new THREE.Group();
viewfinder.position.set(-0.82, 1.12, 0.04);
cameraProduct.add(viewfinder);
addBox(viewfinder, [1.14, 0.54, 0.62], [0, 0, 0], darkMaterial, 0x61e9ff);
addBox(viewfinder, [0.62, 0.34, 0.045], [0, 0, 0.34], glassMaterial);

const sideModule = new THREE.Group();
sideModule.position.set(1.72, -0.15, 0.02);
cameraProduct.add(sideModule);
addBox(sideModule, [0.34, 0.92, 0.42], [0, 0, 0], metalMaterial, 0x61e9ff);
addBox(sideModule, [0.16, 0.52, 0.045], [0, 0, 0.24], limeMaterial);

const batteryModule = new THREE.Group();
batteryModule.position.set(0.05, -1.1, 0.02);
cameraProduct.add(batteryModule);
addBox(batteryModule, [1.8, 0.28, 0.48], [0, 0, 0], darkMaterial, 0x8ad9e6);

const topDial = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.12, 36), limeMaterial);
topDial.rotation.x = Math.PI / 2;
topDial.position.set(0.5, 1.02, 0.12);
cameraProduct.add(topDial);

function clamp01(value) { return Math.max(0, Math.min(1, value)); }
function smoothstep(edge0, edge1, value) {
  const x = clamp01((value - edge0) / (edge1 - edge0));
  return x * x * (3 - 2 * x);
}

function renderAt(rawTime) {
  const time = Math.max(0, Math.min(4.5, Number(rawTime) || 0));
  const travel = smoothstep(0.2, 4.25, time);
  const explode = smoothstep(0.72, 1.32, time) * (1 - smoothstep(2.62, 3.28, time));
  cameraProduct.position.set(-3.0 + travel * 4.55, -0.88 + Math.sin(time * 1.2) * 0.08, -1.15 + travel * 2.3);
  cameraProduct.rotation.set(0.08 + Math.sin(time * 0.8) * 0.07, -0.22 + travel * 0.48, -0.06 + Math.sin(time * 0.65) * 0.035);
  lensAssembly.position.set(0.9, 0.02, 0.34 + explode * 0.82);
  viewfinder.position.set(-0.82, 1.12 + explode * 0.55, 0.04);
  viewfinder.rotation.z = -explode * 0.08;
  sideModule.position.set(1.72 + explode * 0.62, -0.15, 0.02 + explode * 0.18);
  batteryModule.position.set(0.05, -1.1 - explode * 0.55, 0.02 - explode * 0.16);
  topDial.rotation.z = time * 0.38;
  renderer.render(scene, camera);

  const frontWeight = smoothstep(2.05, 2.45, time);
  renderCanvas.style.zIndex = frontWeight < 0.5 ? '2' : '5';
  window.__cineFluxProductScene = {
    ready: true,
    sceneId: 'modular-camera',
    three: '0.181.2',
    time,
    occlusion: frontWeight < 0.5 ? 'behind-subject' : 'in-front-of-subject',
    explodedParts: ['lens', 'viewfinder', 'side-module', 'battery-module'].filter(() => explode > 0.08),
  };
}

window.addEventListener('hf-seek', (event) => renderAt(event.detail?.time));
renderAt(window.__hfThreeTime || 0);
window.__cineFluxProductReady = true;
