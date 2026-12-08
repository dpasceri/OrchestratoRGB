// Saved editor units. The case view maps one unit to 65 mm, with its floor at
// editor Y=-4. Historical XY migration remains available for older layouts.
export const LAYOUT_KEY = 'rgb-fan-map-layout-v2';
export const LEGACY_KEY = 'rgb-fan-map-layout-v1';
export function validLayout(value, ids) {
  if (!value || value.version !== 2 || !value.fans || typeof value.fans !== 'object' || Object.keys(value.fans).length !== ids.length) return false;
  return ids.every(id => {
    const fan = value.fans[id];
    return fan && [fan.position, fan.rotation].every(v => Array.isArray(v) && v.length === 3 && v.every(n => Number.isFinite(n) && Math.abs(n) <= 10000)) && [-1, 0, 1].includes(fan.airflow);
  });
}
export function migrateLayout(fans, legacy) {
  const points = fans.map((fan, i) => {
    const saved = legacy?.version === 1 ? legacy.positions?.[fan.id] : null;
    const valid = saved && [saved.x, saved.y].every(n => Number.isFinite(n) && n >= 0 && n <= 10000);
    return valid ? [saved.x + 120, saved.y + 144] : [140 + (i % 4) * 272, 164 + Math.floor(i / 4) * 292];
  });
  const cx = (Math.min(...points.map(p => p[0])) + Math.max(...points.map(p => p[0]))) / 2;
  const cy = (Math.min(...points.map(p => p[1])) + Math.max(...points.map(p => p[1]))) / 2;
  return {version: 2, fans: Object.fromEntries(fans.map((fan, i) => [fan.id, {
    position: [(points[i][0] - cx) / 100, (cy - points[i][1]) / 100, 0], rotation: [0, 0, 0], airflow: 0,
  }]))};
}
export function normalizeAngle(degrees) { return ((degrees + 180) % 360 + 360) % 360 - 180; }
// Model-only alignment for the Beads scene, seen by eye on real fans. The engine's ring
// datum is 120° clockwise from up, plus half a segment (linkmap._build).
// Calibrate LED faces independently of the square housings and airflow poses.
export const LED_FACE_DATUM = Object.freeze({'fan-2':120,'fan-15':120,'fan-18':120});
export function ledAngle(fanId,count,index) {
  const step=2*Math.PI/count,datum=LED_FACE_DATUM[fanId];
  return index*step+(datum===undefined?0:datum*Math.PI/180+step/2);
}
export function ledPositions(model,fanId) {
  const segments = model === 'QX' ? [[0, 12, 1], [12, 12, 0.76], [24, 6, 0.50], [30, 4, 0.25]] : [[0, 12, 1], [12, 6, 0.50]];
  return segments.flatMap(([start, count, radius]) => Array.from({length: count}, (_, i) => {
    const angle = ledAngle(fanId,count,i);
    return {index: start + i, x: Math.sin(angle) * radius, y: Math.cos(angle) * radius, radius};
  }));
}
