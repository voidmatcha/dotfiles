// One absolute clock for an offline GSAP + Three.js canvas.
// Build one paused timeline per scene. All mix actions must be active before seeking.
export function createSceneSeek({timeline, mixers = [], renderer, scene, camera}) {
  timeline.pause()
  return function seek(seconds) {
    if (!Number.isFinite(seconds) || seconds < 0) throw new RangeError('Invalid scene time')
    timeline.totalTime(seconds, true)
    for (const mixer of mixers) mixer.setTime(seconds)
    renderer.render(scene, camera)
  }
}
