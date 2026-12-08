// Bloom, coming back up: this level's own blur times its weight, plus the wider
// levels below it, spread with a 9-tap tent.
in vec2 uv;
out vec4 color;
uniform sampler2D uWide;      // the accumulated coarser levels
uniform sampler2D uHere;      // this level
uniform vec2 uTexel;          // one texel of uWide
uniform float uWeight;
uniform int uHasWide;
void main() {
    vec3 sum = textureLod(uHere, uv, 0.0).rgb * uWeight;
    if (uHasWide == 1) {
        vec2 t = uTexel;
        vec3 wide = textureLod(uWide, uv, 0.0).rgb * 4.0;
        wide += (textureLod(uWide, uv + vec2(t.x, 0), 0.0).rgb + textureLod(uWide, uv - vec2(t.x, 0), 0.0).rgb
               + textureLod(uWide, uv + vec2(0, t.y), 0.0).rgb + textureLod(uWide, uv - vec2(0, t.y), 0.0).rgb) * 2.0;
        wide += textureLod(uWide, uv + t, 0.0).rgb + textureLod(uWide, uv - t, 0.0).rgb
              + textureLod(uWide, uv + vec2(t.x, -t.y), 0.0).rgb + textureLod(uWide, uv + vec2(-t.x, t.y), 0.0).rgb;
        sum += wide / 16.0;
    }
    color = vec4(sum, 1.0);
}
