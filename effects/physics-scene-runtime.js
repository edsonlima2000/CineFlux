import * as THREE from 'three';
import { applyBake } from './physics_player.js';
import bake from './physics-multibody.js';

const canvas = document.querySelector('#three-scene');
if (!canvas) throw new Error('Three.js scene canvas is missing');

const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(1);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.setClearColor(0x050b12, 0);

const scene = new THREE.Scene();
scene.background = null;
const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 100);
camera.position.set(4.9, 4.7, 7.4);
camera.lookAt(0, 1.45, 0);
scene.add(new THREE.HemisphereLight(0xdcecff, 0x151b2a, 2.0));
const key = new THREE.DirectionalLight(0xffffff, 3.1);
key.position.set(3, 7, 5);
scene.add(key);
const rim = new THREE.PointLight(0xcaff62, 32, 12);
rim.position.set(-3, 3.8, -1.5);
scene.add(rim);

const floor = new THREE.Mesh(
  new THREE.PlaneGeometry(4.3, 3.0),
  new THREE.MeshStandardMaterial({ color: 0x101c27, roughness: 0.84, metalness: 0.16 }),
);
floor.rotation.x = -Math.PI / 2;
floor.position.y = 0.015;
scene.add(floor);
const grid = new THREE.GridHelper(4.3, 18, 0x315064, 0x1c2b38);
grid.position.y = 0.025;
scene.add(grid);
const edge = new THREE.LineBasicMaterial({ color: 0x91aaba, transparent: true, opacity: 0.72 });
const walls = [
  [[-1.85, 0.52, 0], [0.08, 1.04, 2.5]],
  [[1.85, 0.52, 0], [0.08, 1.04, 2.5]],
  [[0, 0.52, -1.22], [3.78, 1.04, 0.08]],
  [[0, 0.52, 1.22], [3.78, 1.04, 0.08]],
];
for (const [position, size] of walls) {
  const geometry = new THREE.BoxGeometry(...size);
  const mesh = new THREE.Mesh(geometry, new THREE.MeshStandardMaterial({ color: 0x233646, transparent: true, opacity: 0.22, roughness: 0.4 }));
  mesh.position.set(...position);
  scene.add(mesh);
  const lines = new THREE.LineSegments(new THREE.EdgesGeometry(geometry), edge);
  lines.position.set(...position);
  scene.add(lines);
}

function labelTexture(text) {
  const textureCanvas = document.createElement('canvas');
  textureCanvas.width = 512;
  textureCanvas.height = 256;
  const context = textureCanvas.getContext('2d');
  context.fillStyle = 'rgba(6,14,20,.9)';
  context.fillRect(8, 8, 496, 240);
  context.strokeStyle = '#caff62';
  context.lineWidth = 10;
  context.strokeRect(12, 12, 488, 232);
  context.fillStyle = '#ffffff';
  context.font = '900 78px Inter,Arial,sans-serif';
  context.textAlign = 'center';
  context.textBaseline = 'middle';
  context.fillText(text, 256, 128, 450);
  const texture = new THREE.CanvasTexture(textureCanvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

const colors = [0xcaff62, 0x7dd3fc, 0xff7a59, 0xc4a1ff, 0xffd84d, 0x55e6c1, 0xff6b9b, 0x83aaff, 0xffad5a];
const meshes = {};
Object.entries(bake.bodies).forEach(([id, body], index) => {
  const [width, height, depth] = body.size;
  const group = new THREE.Group();
  const geometry = new THREE.BoxGeometry(width, height, depth);
  const color = colors[index % colors.length];
  const material = new THREE.MeshStandardMaterial({ color, roughness: 0.32, metalness: 0.28, emissive: color, emissiveIntensity: 0.07 });
  group.add(new THREE.Mesh(geometry, material));
  group.add(new THREE.LineSegments(new THREE.EdgesGeometry(geometry), new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.82 })));
  const plate = new THREE.Mesh(
    new THREE.PlaneGeometry(width * 0.82, height * 0.66),
    new THREE.MeshBasicMaterial({ map: labelTexture(body.tag || '3D'), transparent: true, depthWrite: false }),
  );
  plate.position.z = depth / 2 + 0.008;
  group.add(plate);
  scene.add(group);
  meshes[id] = group;
});

function resize() {
  const box = canvas.getBoundingClientRect();
  const width = Math.max(1, Math.round(box.width));
  const height = Math.max(1, Math.round(box.height));
  renderer.setSize(width, height, false);
  camera.aspect = width / height;
  camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(canvas);
resize();

function renderAt(time) {
  const bounded = Math.max(0, Math.min(Number(bake.duration) || 4.5, Number(time) || 0));
  applyBake(bake, meshes, bounded);
  renderer.render(scene, camera);
}
window.addEventListener('hf-seek', (event) => renderAt(event.detail.time));
renderAt(window.__hfThreeTime || 0);
window.__cineFluxPhysicsReady = true;
