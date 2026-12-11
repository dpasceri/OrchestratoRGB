// A shooting star: one thin streak, drawn only while one is falling.
uniform vec2 uRes;
uniform vec4 uMeteor;            // xy its head (picture heights), zw the way it flies (unit)
uniform vec4 uMeteorLook;        // x: length of its train, y: brightness, z: half width
out vec2 vAt;                    // x: along the train from the head (0) back (1), y: across in half widths
void main() {
    vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    vec2 along = uMeteor.zw, across = vec2(-along.y, along.x);
    float reach = uMeteorLook.z * 5.0;
    vec2 p = uMeteor.xy + along * (reach - corner.x * (uMeteorLook.x + 2.0 * reach)) + across * (corner.y * 2.0 - 1.0) * reach;
    vAt = vec2((corner.x * (uMeteorLook.x + 2.0 * reach) - reach) / uMeteorLook.x, (corner.y * 2.0 - 1.0) * 5.0);
    gl_Position = vec4(p / vec2(uRes.x / uRes.y, 1.0) * 2.0, 0.0, 1.0);
}
