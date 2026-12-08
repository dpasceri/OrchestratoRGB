// The moon's light as a cloud in front of it receives it: the lit face (the scene's bake, read
// as the scene reads it) on its disc and nothing round it, over a square reaching uReach moon
// radii from its middle. Its mip levels are that light spread wider and wider: a cloud takes
// the crescent's light through the forward glow of its drops, which follows the crescent's
// own arc (screen.frag reads a few of those levels together).
in vec2 uv;
out vec4 o;
uniform sampler2D uFace;         // moon_light.frag's picture
uniform float uPad;              // how many radii that picture reaches
uniform float uReach;            // how many radii this one reaches
uniform float uDots;             // this picture's dots across
void main() {
    vec2 m = (uv * 2.0 - 1.0) * uReach;
    float disc = clamp((1.0 - length(m)) * 0.5 * uDots / uReach + 0.5, 0.0, 1.0);
    o = vec4(textureLod(uFace, m / (2.0 * uPad) + 0.5, 0.0).rgb * disc, 1.0);
}
