in vec2 vAt;
flat in vec3 vLight;
flat in float vGlare;
out vec4 color;
void main() {
    float d2 = dot(vAt, vAt);
    float light = exp(-d2) + vGlare / pow(1.0 + d2 * 0.25, 1.5);
    color = vec4(vLight * light, 0.0);                                // blended 'behind': times how much sky shows here
}
