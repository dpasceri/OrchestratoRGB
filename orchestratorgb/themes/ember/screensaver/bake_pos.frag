// Bake, once: where on the bed each pixel looks, shrunk to the size the heat is kept at.
// Out: x, z, cover (1 where there is bed), and the nearest depth in the pixel's block
// (what a spark must be in front of to be seen).
in vec2 uv;
out vec4 color;
uniform sampler2D uPosFull;      // x * cover, z * cover, cover (blurred as the lens blurs the picture)
uniform sampler2D uGeo;          // a = depth, sharp
void main() {
    vec4 a = textureLod(uPosFull, uv, 2.0);
    // just outside the bed's edge the lens still spreads a little light: reach for the nearest bed
    if (a.b < 0.5) { vec4 wide = textureLod(uPosFull, uv, 5.0); a = mix(wide, a, smoothstep(0.0, 0.5, a.b)); }
    ivec2 base = ivec2(gl_FragCoord.xy) * 4, size = textureSize(uGeo, 0);
    float depth = 1e4;
    for (int y = 0; y < 4; y++) for (int x = 0; x < 4; x++)
        depth = min(depth, texelFetch(uGeo, min(base + ivec2(x, y), size - 1), 0).a);
    color = vec4(a.rgb, depth);
}
