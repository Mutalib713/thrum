// The 3D person for shot 4: "Phone in Hand" by restore50 (CC BY 4.0), with a clean Pixel-sized phone laid exactly
// on the model's own phone. The screen shows a canvas we draw every frame (the app UI).
// Screen plane measured 2026-11-29 by ray-casting the corners of the model's dark screen (see test3d.html).
import * as THREE from 'three';
import { GLTFLoader } from './vendor/jsm/loaders/GLTFLoader.js';
import { RoomEnvironment } from './vendor/jsm/environments/RoomEnvironment.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
// Measured: top edge (A,B) and bottom edge (D,C) of the model's screen, in model units (~metres).
const A = V(-0.0078, 0.452, 0.4229), B = V(-0.0729, 0.4432, 0.4237), C = V(-0.0654, 0.4033, 0.3432), D = V(-0.001, 0.4189, 0.3541);
const TOP = A.clone().add(B).multiplyScalar(0.5), BOT = D.clone().add(C).multiplyScalar(0.5);
export const UP = TOP.clone().sub(BOT).normalize();
const RIGHT0 = B.clone().sub(A).normalize();
export const N = RIGHT0.clone().cross(UP).normalize();          // screen normal, faces the viewer over his shoulder
export const RIGHT = UP.clone().cross(N).normalize();           // re-orthogonalised
export const PW = 0.072, PH = 0.155, PD = 0.0085;               // phone size: close to a Pixel 6 Pro
export const CENTER = TOP.clone().addScaledVector(UP, 0.012 - PH / 2).addScaledVector(N, 0.0035);

export async function createPerson(W, H, screenCanvas) {
  const cv = document.createElement('canvas'); cv.width = W; cv.height = H;
  const r = new THREE.WebGLRenderer({ canvas: cv, antialias: true, alpha: true, preserveDrawingBuffer: true });
  r.setSize(W, H, false); r.outputColorSpace = THREE.SRGBColorSpace; r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.05;
  r.setClearColor(0x000000, 0);
  const scene = new THREE.Scene();
  scene.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), 0.04).texture;
  const key = new THREE.DirectionalLight(0xffffff, 1.6); key.position.set(-1.2, 2.2, 1.4); scene.add(key);   // one key light, upper left
  const gltf = await new GLTFLoader().loadAsync('assets/phone_in_hand.glb');
  scene.add(gltf.scene);

  // Phone: rounded slab + screen plane, oriented on the measured basis.
  const phone = new THREE.Group();
  const shape = new THREE.Shape(), w = PW, h = PH, rr = 0.009;
  shape.moveTo(-w / 2 + rr, -h / 2); shape.lineTo(w / 2 - rr, -h / 2); shape.quadraticCurveTo(w / 2, -h / 2, w / 2, -h / 2 + rr);
  shape.lineTo(w / 2, h / 2 - rr); shape.quadraticCurveTo(w / 2, h / 2, w / 2 - rr, h / 2); shape.lineTo(-w / 2 + rr, h / 2);
  shape.quadraticCurveTo(-w / 2, h / 2, -w / 2, h / 2 - rr); shape.lineTo(-w / 2, -h / 2 + rr); shape.quadraticCurveTo(-w / 2, -h / 2, -w / 2 + rr, -h / 2);
  const body = new THREE.Mesh(new THREE.ExtrudeGeometry(shape, { depth: PD, bevelEnabled: true, bevelThickness: 0.0012, bevelSize: 0.0012, bevelSegments: 3, curveSegments: 10 }),
    new THREE.MeshStandardMaterial({ color: 0x111116, metalness: 0.7, roughness: 0.28 }));
  body.position.z = -PD; phone.add(body);
  const tex = new THREE.CanvasTexture(screenCanvas); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  const sw = PW - 0.0034, sh = PH - 0.0034;
  const screenGeo = new THREE.ShapeGeometry((() => { const s = new THREE.Shape(), r2 = 0.0075; s.moveTo(-sw / 2 + r2, -sh / 2); s.lineTo(sw / 2 - r2, -sh / 2); s.quadraticCurveTo(sw / 2, -sh / 2, sw / 2, -sh / 2 + r2); s.lineTo(sw / 2, sh / 2 - r2); s.quadraticCurveTo(sw / 2, sh / 2, sw / 2 - r2, sh / 2); s.lineTo(-sw / 2 + r2, sh / 2); s.quadraticCurveTo(-sw / 2, sh / 2, -sw / 2, sh / 2 - r2); s.lineTo(-sw / 2, -sh / 2 + r2); s.quadraticCurveTo(-sw / 2, -sh / 2, -sw / 2 + r2, -sh / 2); return s; })(), 12);
  // ShapeGeometry UVs are in shape units: remap to 0..1
  const uv = screenGeo.attributes.uv, pos = screenGeo.attributes.position;
  for (let i = 0; i < uv.count; i++) uv.setXY(i, (pos.getX(i) + sw / 2) / sw, (pos.getY(i) + sh / 2) / sh);
  const screen = new THREE.Mesh(screenGeo, new THREE.MeshBasicMaterial({ map: tex, toneMapped: false }));
  screen.position.z = 0.0013; phone.add(screen);
  const glass = new THREE.Mesh(screenGeo, new THREE.MeshStandardMaterial({ color: 0xffffff, transparent: true, opacity: 0.08, metalness: 0, roughness: 0.05 }));
  glass.position.z = 0.0016; phone.add(glass);
  const m = new THREE.Matrix4().makeBasis(RIGHT, UP, N); phone.quaternion.setFromRotationMatrix(m); phone.position.copy(CENTER);
  scene.add(phone);

  const cam = new THREE.PerspectiveCamera(30, W / H, 0.005, 20);
  return {
    canvas: cv, cam,
    // eye/target in model space; roll keeps the phone's "up" pointing up on screen when close
    render(eye, target, fov, up = [0, 1, 0]) {
      cam.fov = fov; cam.updateProjectionMatrix(); cam.position.copy(eye); cam.up.set(...up); cam.lookAt(target);
      tex.needsUpdate = true; r.render(scene, cam); return cv;
    },
    // project a point on the phone screen (u,v in 0..1 from top-left) to canvas pixels
    project(u, v) {
      const p = CENTER.clone().addScaledVector(RIGHT, (u - 0.5) * sw).addScaledVector(UP, (0.5 - v) * sh).addScaledVector(N, 0.0016).project(cam);
      return [(p.x + 1) / 2 * W, (1 - p.y) / 2 * H];
    },
  };
}
