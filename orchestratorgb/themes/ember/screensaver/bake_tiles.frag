// Bake, once: for the lens blur. Pass 0: the widest blur disc in each tile of the
// picture. Pass 1: how far each tile must look around to gather every disc that
// can reach it.
out vec4 color;
uniform sampler2D uGeo;         // pass 0: a = depth
uniform sampler2D uTiles;       // pass 1
uniform int uPass;
uniform int uTile;              // pixels per tile
uniform vec3 uLens;             // blur at infinity (pixels), focus distance, widest blur (pixels)
float cocOf(float z) { return clamp(uLens.x * (1.0 - uLens.y / z), -uLens.z, uLens.z); }
void main() {
    ivec2 here = ivec2(gl_FragCoord.xy);
    float found = 0.0;
    if (uPass == 0) {
        ivec2 size = textureSize(uGeo, 0);
        for (int y = 0; y < uTile; y++) for (int x = 0; x < uTile; x++) {
            ivec2 q = here * uTile + ivec2(x, y);
            if (q.x >= size.x || q.y >= size.y) continue;
            float z = texelFetch(uGeo, q, 0).a;
            if (z < 9000.0) found = max(found, abs(cocOf(z)));
        }
    } else {
        ivec2 size = textureSize(uTiles, 0);
        float tile = float(uTile);
        int reach = int(ceil(uLens.z / tile)) + 3;
        for (int y = -reach; y <= reach; y++) for (int x = -reach; x <= reach; x++) {
            ivec2 q = here + ivec2(x, y);
            if (q.x < 0 || q.y < 0 || q.x >= size.x || q.y >= size.y) continue;
            float m = texelFetch(uTiles, q, 0).r;
            float dist = length(vec2(x, y)) * tile;
            if (m > 0.6 && m >= dist - 2.5 * tile) found = max(found, min(m, dist + 2.5 * tile));
        }
    }
    color = vec4(found);
}
