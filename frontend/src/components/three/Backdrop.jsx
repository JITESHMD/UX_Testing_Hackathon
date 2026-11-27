/** Loads the 3D scene lazily; a plain brand-colour background shows without WebGL. */
import { Component, lazy, Suspense } from 'react';

const WaveScene = lazy(() => import('./WaveScene'));

class Boundary extends Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    return this.state.failed ? null : this.props.children;
  }
}

const supported = (() => {
  try {
    return !!document.createElement('canvas').getContext('webgl2');
  } catch {
    return false;
  }
})();

export default function Backdrop({ className = '' }) {
  return (
    <div aria-hidden="true" className={`pointer-events-none absolute inset-0 overflow-hidden bg-hx-black ${className}`}>
      {supported && <Boundary><Suspense fallback={null}><WaveScene /></Suspense></Boundary>}
    </div>
  );
}
