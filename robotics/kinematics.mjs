const TAU = Math.PI * 2;
export const LINKS = Object.freeze({ first: 160, second: 120 });
export const clamp = (value, min, max) => Math.min(max, Math.max(min, value));

/** Ideal planar two-link inverse kinematics. Coordinates and lengths are millimetres. */
export function solveIK(x, y, branch = 1, first = LINKS.first, second = LINKS.second) {
  if (![x, y, first, second].every(Number.isFinite) || first <= 0 || second <= 0) {
    throw new RangeError('Coordinates must be finite and link lengths must be positive.');
  }
  const radius = Math.hypot(x, y), inner = Math.abs(first - second), outer = first + second;
  const distance = clamp(radius, inner, outer);
  const direction = radius > 1e-12 ? Math.atan2(y, x) : 0;
  const target = { x: distance * Math.cos(direction), y: distance * Math.sin(direction) };
  const theta2 = (branch < 0 ? -1 : 1) * Math.acos(clamp((distance ** 2 - first ** 2 - second ** 2) / (2 * first * second), -1, 1));
  const theta1 = direction - Math.atan2(second * Math.sin(theta2), first + second * Math.cos(theta2));
  const elbow = { x: first * Math.cos(theta1), y: first * Math.sin(theta1) };
  const end = { x: elbow.x + second * Math.cos(theta1 + theta2), y: elbow.y + second * Math.sin(theta1 + theta2) };
  return { theta1, theta2, elbow, end, radius, inner, outer, reachable: radius >= inner - 1e-9 && radius <= outer + 1e-9, target };
}

export function makePath(name) {
  if (name === 'square') return [{x:75,y:35},{x:185,y:35},{x:185,y:145},{x:75,y:145},{x:75,y:35}];
  if (name === 'monogram') return [{x:65,y:30},{x:65,y:155},{x:130,y:80},{x:195,y:155},{x:195,y:30}];
  return Array.from({length:121}, (_, i) => ({x:140 + 60 * Math.cos(i * TAU / 120), y:95 + 60 * Math.sin(i * TAU / 120)}));
}

export function measurePath(points) {
  if (!Array.isArray(points) || points.length < 2) throw new RangeError('A path needs at least two points.');
  const distances = [0];
  for (let i=1;i<points.length;i++) distances.push(distances[i-1] + Math.hypot(points[i].x-points[i-1].x, points[i].y-points[i-1].y));
  return {points, distances, length:distances.at(-1)};
}

/** Sample by arc length, giving constant tool speed along straight path segments. */
export function samplePath(path, progress) {
  const distance = clamp(progress, 0, 1) * path.length;
  let i = 1;
  while (i < path.distances.length-1 && path.distances[i] < distance) i++;
  const segment = path.distances[i] - path.distances[i-1];
  const t = segment ? (distance - path.distances[i-1]) / segment : 0;
  const a=path.points[i-1], b=path.points[i];
  return {x:a.x+(b.x-a.x)*t, y:a.y+(b.y-a.y)*t};
}
