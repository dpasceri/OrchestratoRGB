// The pool's map. Its slope and its glow are drawn each frame into two pictures laid
// out the way the eye sees the pool: across = x / z, up = 1 / z (both from the eye),
// so a texel is about the same size on the screen wherever it is.
#ifndef BEADS_POOL
#define BEADS_POOL
const float MAP_V0 = 1.0 / MAP_Z1, MAP_V1 = 1.0 / MAP_Z0;
// a place on the pool, relative to the eye (x, z) -> the map (0..1); outside 0..1 the pool is flat and dark
vec2 toMap(vec2 q) { return vec2(0.5 + 0.5 * q.x / (q.y * MAP_U), (1.0 / q.y - MAP_V0) / (MAP_V1 - MAP_V0)); }
// a box round a disc on the pool (middle `at` from the eye, radius `reach`), as clip coordinates and as (x/z, 1/z)
bool mapBox(vec2 at, float reach, int vertex, out vec2 m, out vec4 clip) {
    float z0 = max(at.y - reach, MAP_Z0), z1 = min(at.y + reach, MAP_Z1);
    if (z0 >= z1) return false;
    float xl = at.x - reach, xr = at.x + reach;
    vec2 corner = vec2(vertex & 1, vertex >> 1);
    m = mix(vec2(min(xl / z0, xl / z1), 1.0 / z1), vec2(max(xr / z0, xr / z1), 1.0 / z0), corner);
    clip = vec4(m.x / MAP_U, (m.y - MAP_V0) / (MAP_V1 - MAP_V0) * 2.0 - 1.0, 0.0, 1.0);
    return true;
}
#endif
