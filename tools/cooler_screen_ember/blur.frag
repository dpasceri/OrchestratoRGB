// One way of a Gaussian blur (sigma in texels along uStep).
uniform sampler2D uFrom;
uniform vec2 uStep;
uniform float uSigma;
in vec2 uv;
out vec4 fragColor;
void main() {
    vec3 sum = vec3(0.0);
    float total = 0.0;
    int reach = int(ceil(3.0 * uSigma));
    for (int k = -reach; k <= reach; k++) {
        float w = exp(-0.5 * float(k * k) / (uSigma * uSigma));
        sum += w * texture(uFrom, uv + uStep * float(k)).rgb;
        total += w;
    }
    fragColor = vec4(sum / total, 1.0);
}
