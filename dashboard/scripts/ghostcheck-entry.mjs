/**
 * Evidence page for the Ghost mascot: renders Ghost.tsx alone on a dark
 * turntable at one of three angles (?angle=a|b|c), screenshotted by
 * scripts/ghost-evidence.mjs. Dev/evidence only.
 */
import { createElement, useEffect } from 'react'
import { createRoot } from 'react-dom/client'
import { Canvas } from '@react-three/fiber'
import Ghost from '../src/necropolis/Ghost.tsx'

const note = document.getElementById('note')
const angle = new URLSearchParams(location.search).get('angle') ?? 'a'
const cameraByAngle = {
  a: [0, -0.15, 4.7],
  b: [2.4, 0.25, 3.5],
  c: [4.3, -0.1, 1.3],
}

function GhostReady() {
  useEffect(() => {
    note.textContent = `ready | ${window.__camInfo ?? 'no cam info'}`
  }, [])
  return null
}

createRoot(document.getElementById('root')).render(
  createElement(
    Canvas,
    {
      camera: { position: cameraByAngle[angle] ?? cameraByAngle.a, fov: 38 },
      gl: { antialias: true },
      onCreated: ({ camera, scene }) => {
        camera.lookAt(0, -0.35, 0)
        window.__ghostScene = scene
        window.__camInfo = `cam ${camera.position.toArray().map((v) => v.toFixed(2))} fov ${camera.fov} quat ${camera.quaternion.toArray().map((v) => v.toFixed(2))}`
      },
    },
    createElement('color', { attach: 'background', args: ['#171226'] }),
    createElement('hemisphereLight', { args: ['#8981a8', '#241c30', 0.85] }),
    createElement('directionalLight', { position: [3, 5, 4], intensity: 1.3, color: '#cfd6ff' }),
    createElement(Ghost, { position: [0, -1.35, 0], scale: 1.7 }),
    createElement(GhostReady, null),
  ),
)
