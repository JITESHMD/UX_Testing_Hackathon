/** Abstract flowing surfaces in brand colours, following the "Technology" imagery guidance. */
import { Canvas, useFrame } from '@react-three/fiber';
import { useReducedMotion } from 'framer-motion';
import { useMemo, useRef } from 'react';
import { Color, DoubleSide, PlaneGeometry } from 'three';

const RIBBONS = [
  { from: '#07125e', to: '#3c2cda', y: -1.5, z: -1.6, tilt: -1.05, speed: 0.28, height: 0.85 },
  { from: '#3c2cda', to: '#1d86ff', y: -0.5, z: -0.7, tilt: -0.9, speed: 0.36, height: 0.65 },
  { from: '#1d86ff', to: '#14cbde', y: -2.1, z: 0.2, tilt: -1.15, speed: 0.22, height: 0.5 },
];

function Ribbon({ from, to, y, z, tilt, speed, height, offset }) {
  const mesh = useRef();
  const geometry = useMemo(() => {
    const plane = new PlaneGeometry(18, 4.4, 150, 44);
    const colours = [];
    const a = new Color(from);
    const b = new Color(to);
    const position = plane.attributes.position;
    for (let i = 0; i < position.count; i += 1) {
      const mix = a.clone().lerp(b, (position.getX(i) + 9) / 18);
      colours.push(mix.r, mix.g, mix.b);
    }
    plane.setAttribute('color', plane.attributes.position.clone());
    plane.attributes.color.array.set(colours);
    return plane;
  }, [from, to]);
  const base = useMemo(() => Float32Array.from(geometry.attributes.position.array), [geometry]);

  const shape = (time) => {
    const position = mesh.current.geometry.attributes.position;
    for (let i = 0; i < position.count; i += 1) {
      const x = base[i * 3];
      const v = base[i * 3 + 1];
      position.setZ(i, Math.sin(x * 0.55 + time * speed * 2 + offset) * height
        + Math.cos(v * 1.1 + x * 0.3 - time * speed + offset) * height * 0.55);
    }
    position.needsUpdate = true;
    mesh.current.geometry.computeVertexNormals();
  };
  useFrame(({ clock }) => shape(clock.elapsedTime));

  return (
    <mesh ref={mesh} geometry={geometry} position={[0, y, z]} rotation={[tilt, 0, 0.12]}>
      <meshStandardMaterial vertexColors side={DoubleSide} roughness={0.42} metalness={0.18} transparent opacity={0.9} />
    </mesh>
  );
}

export default function WaveScene() {
  const still = useReducedMotion();
  return (
    <Canvas aria-hidden="true" camera={{ position: [0, 0.4, 6], fov: 46 }} dpr={[1, 1.5]} frameloop={still ? 'demand' : 'always'}>
      <ambientLight intensity={0.9} />
      <directionalLight position={[2, 5, 4]} intensity={2.1} />
      <directionalLight position={[-5, -1, 2]} intensity={0.9} color="#14cbde" />
      {RIBBONS.map((ribbon, i) => <Ribbon key={ribbon.from + ribbon.to} {...ribbon} offset={i * 2.1} />)}
    </Canvas>
  );
}
