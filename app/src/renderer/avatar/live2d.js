// Live2D is optional: its runtime is downloaded by the user (npm run fetch-live2d) under its own licence.
// Nothing is requested, and nothing can throw, unless a model exists and the runtime loads.

function load(src) {
  return new Promise((resolve) => {
    const script = document.createElement('script');
    script.src = src;
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.head.append(script);
  });
}

/**
 * @param {boolean} hasModels whether any Live2D model is installed
 * @returns {Promise<boolean>} true when Live2D models can be drawn
 */
export async function loadLive2D(hasModels) {
  if (!hasModels) return false;
  if (!window.Live2DCubismCore && !(await load('../../assets/live2dcubismcore.min.js'))) return false;
  if (!(await load('../../node_modules/pixi-live2d-display/dist/cubism4.min.js'))) return false;
  return Boolean(window.PIXI?.live2d?.Live2DModel); // the plugin throws while loading when the runtime is missing
}
