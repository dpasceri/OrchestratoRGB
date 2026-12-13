in vec2 uv;
out vec4 color;
uniform sampler2D uLast;
uniform float uDt;
void main() {
    // dt-based, so the trail is the same length at any frame rate: half gone every 0.35 s
    color = texture(uLast, uv) * exp2(-uDt / 0.35);
}
