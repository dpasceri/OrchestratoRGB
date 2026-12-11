in vec2 vAt;
out vec4 color;
uniform vec4 uMeteorLook;
void main() {
    float back = max(vAt.x, 0.0);
    float train = exp(-4.5 * back) * (1.0 - smoothstep(0.75, 1.0, back));           // bright at the head, thinning out behind
    float ahead = vAt.x < 0.0 ? exp(-pow(vAt.x * uMeteorLook.x / uMeteorLook.z, 2.0)) : 1.0;
    float body = exp(-vAt.y * vAt.y * (1.0 + 3.0 * back)) * train * ahead;
    vec3 tint = mix(vec3(0.80, 0.92, 1.0), vec3(0.55, 0.75, 1.0), back);
    color = vec4(tint * (uMeteorLook.y * body), 0.0);                                // blended 'behind': the trees hide it
}
