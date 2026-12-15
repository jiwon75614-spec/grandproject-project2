import {distance} from '../shared/navigation.mjs';

const pi = Math.PI / 180;
function heading(a, b) {
 const north = b[0] - a[0];
 const east = (b[1] - a[1]) * Math.cos((a[0] + b[0]) * pi / 2);
 return Math.atan2(east, north) / pi;
}

export function routeSteps(walk, zones) {
 const {points, ids} = walk;
 const distanceAt = [0];
 for (let i = 1; i < points.length; i++) {
  distanceAt.push(distanceAt[i - 1] + distance(points[i - 1], points[i]));
 }
 const last = points.length - 1;
 const starts = [{index: 0, direction: 'straight'}];
 for (let i = 1; i < last; i++) {
  if (distanceAt[i] - distanceAt[starts.at(-1).index] < 12 || distanceAt[last] - distanceAt[i] < 8) continue;
  let before = i - 1, after = i + 1;
  while (before > 0 && distanceAt[i] - distanceAt[before] < 10) before--;
  while (after < last && distanceAt[after] - distanceAt[i] < 10) after++;
  const angle = (heading(points[i], points[after]) - heading(points[before], points[i]) + 540) % 360 - 180;
  if (Math.abs(angle) >= 40) starts.push({index: i, direction: angle > 0 ? 'right' : 'left'});
 }
 const scale = distanceAt[last] > 0 ? walk.distance / distanceAt[last] : 0;
 const metersAt = distanceAt.map(m => m * scale);
 const steps = starts.filter(({index}) => index < last).map(({index, direction}, i) => {
  const end = starts[i + 1]?.index ?? last;
  const landmark = zones.reduce((closest, zone) =>
   !closest || distance(points[end], zone.position) < distance(points[end], closest.position) ? zone : closest, null);
  return {id: ids[index], direction, start: index, end, meters: metersAt[end] - metersAt[index], landmark};
 });
 return {steps, metersAt};
}
