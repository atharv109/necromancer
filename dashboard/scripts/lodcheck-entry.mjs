/**
 * Render one Meshy model LOD at one turntable angle, for LOD evidence.
 * Query: ?model=<name>&lod=<full|mid|far>&angle=<a|b|c>
 * Served by the vite dev server from lodcheck.html (dev/evidence only).
 */
import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'

const note = document.getElementById('note')
const params = new URLSearchParams(location.search)
const model = params.get('model') ?? 'headstone-gothic'
const lod = params.get('lod') ?? 'full'
const angle = params.get('angle') ?? 'a'
const distMult = Number(params.get('dist') ?? '1')
const suffix = lod === 'full' ? '' : `-${lod}`
const file = `models/${model}${suffix}.glb`

const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true })
renderer.setSize(520, 520)
renderer.setPixelRatio(1)
renderer.outputColorSpace = THREE.SRGBColorSpace
renderer.toneMapping = THREE.NoToneMapping
document.body.appendChild(renderer.domElement)

const scene = new THREE.Scene()
scene.background = new THREE.Color(0x171226)
scene.fog = null

scene.add(new THREE.HemisphereLight(0x8981a8, 0x241c30, 0.9))
const key = new THREE.DirectionalLight(0xcfd6ff, 1.6)
key.position.set(4, 7, 5)
scene.add(key)
const rim = new THREE.DirectionalLight(0x7fd6b2, 0.7)
rim.position.set(-5, 3, -4)
scene.add(rim)

const camera = new THREE.PerspectiveCamera(38, 1, 0.01, 400)
const loader = new GLTFLoader()

loader.load(
  file,
  (gltf) => {
    const obj = gltf.scene
    scene.add(obj)
    obj.updateMatrixWorld(true)
    const box = new THREE.Box3().setFromObject(obj)
    const center = box.getCenter(new THREE.Vector3())
    const radius = Math.max(0.02, box.getSize(new THREE.Vector3()).length() / 2)
    // azimuth/elevation per angle tag: a=front, b=three-quarter, c=profile
    const azimuth = { a: 0, b: 40, c: 95 }[angle] ?? 0
    const elevation = { a: 8, b: 4, c: -8 }[angle] ?? 0
    const phi = (elevation * Math.PI) / 180
    const theta = (azimuth * Math.PI) / 180
    const distance = radius * 2.1 * distMult
    camera.position.set(
      center.x + distance * Math.cos(phi) * Math.sin(theta),
      center.y + distance * Math.sin(phi),
      center.z + distance * Math.cos(phi) * Math.cos(theta),
    )
    camera.lookAt(center)
    const tris = obj.traverse ? (() => {
      let t = 0
      obj.traverse((c) => {
        const mesh = c
        if (mesh.isMesh) {
          const geo = mesh.geometry
          t += geo.index ? geo.index.count / 3 : geo.attributes.position.count / 3
        }
      })
      return t
    })() : 0
    renderer.render(scene, camera)
    note.textContent = `ready|${model}|${lod}|${angle}|tris:${Math.round(tris)}`
  },
  undefined,
  (error) => {
    note.textContent = `error|${model}|${lod}|${angle}|${error}`
  },
)
