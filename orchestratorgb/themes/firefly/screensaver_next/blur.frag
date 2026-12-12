// One direction of a soft blur, for the slabs nearer than the lens holds sharp.
in vec2 uv;
out vec4 color;
uniform sampler2D uSrc;
uniform vec2 uStep;           // one texel along the blur's direction
uniform float uSigma;         // in texels
void main() {
    int reach = int(ceil(2.6 * uSigma));
    vec4 sum = vec4(0.0);
    float total = 0.0;
    for (int i = -reach; i <= reach; i++) {
        float w = exp(-0.5 * float(i * i) / (uSigma * uSigma));
        sum += w * textureLod(uSrc, uv + uStep * float(i), 0.0);
        total += w;
    }
    color = sum / total;
}
