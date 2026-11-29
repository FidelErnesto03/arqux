import { createSvgRenderer } from './svg-renderer.mjs';
import { createCanvasRenderer } from './canvas-renderer.mjs';

export const SUPPORTED_RENDERERS = ['svg', 'canvas'];

export function createRenderer(kind) {
  if (kind === 'svg') return createSvgRenderer();
  if (kind === 'canvas') return createCanvasRenderer();
  throw new Error(`unsupported renderer: ${kind}`);
}

export function swapRenderer(container, graph, kind, options = {}) {
  container.replaceChildren();
  const renderer = createRenderer(kind);
  renderer.mount(container, graph, options);
  return renderer;
}
