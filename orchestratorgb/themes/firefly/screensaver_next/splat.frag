in vec2 vLocal;
flat in vec4 vW0;
flat in vec4 vW1;
flat in vec4 vW2;
layout(location = 0) out vec4 light0;
layout(location = 1) out vec4 light1;
layout(location = 2) out vec4 light2;
uniform vec4 uFront;
uniform float uReach;
void main() {
    float d2 = dot(vLocal, vLocal);
    float edge = clamp(1.0 - d2 / (uReach * uReach), 0.0, 1.0);
    float fall = uFront.x > 0.0 ? exp(-2.0 * d2) * edge                          // the front: a soft round patch
                                : edge * edge / ((1.0 + d2) * (1.0 + d2));       // the pool: bright at the firefly, a long skirt
    light0 = vW0 * fall; light1 = vW1 * fall; light2 = vW2 * fall;
}
