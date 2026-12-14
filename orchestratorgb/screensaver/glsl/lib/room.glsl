// Where a point of the picture is in the room: the same frame and millimetres the lights' places have
// (orchestratorgb/themes/room.py: from the middle of the floor under the PC's case, +x toward that case's
// front, +y up, +z toward its glass side). With it a scene can be one thing with the lights round the screen:
// the same function of place and time, asked here for each pixel's place.
//
//     #include "lib/room.glsl"
//     vec3 p = roomAt(uv);                 // uv as a full-screen shader has it: 0..1 from the bottom left
//
// The uniforms are the kit's: kit.room() (engine.Kit). The glass is the monitor's picture as the PC's room
// table has it, bent on its round where it is curved; on a PC with no table it is a stand-in, flat, 900 mm
// across (engine.stand_in), so a scene has one way to draw.
uniform vec3 uGlassMid;      // the middle of the picture
uniform vec3 uGlassRight;    // the way its right is, at the middle (length one)
uniform vec3 uGlassUp;       // the way its top is (length one)
uniform vec3 uGlassOut;      // the way it faces, toward whoever looks at it (length one)
uniform vec2 uGlassSize;     // millimetres: across (along its curve), and down
uniform float uGlassBend;    // millimetres: the radius of the round it is bent on, its ends toward whoever looks; 0 = flat

vec3 roomAt(vec2 at) {
    float along = (at.x - 0.5) * uGlassSize.x, high = (at.y - 0.5) * uGlassSize.y;
    vec2 bent = uGlassBend > 0.0
        ? vec2(uGlassBend * sin(along / uGlassBend), uGlassBend * (1.0 - cos(along / uGlassBend)))
        : vec2(along, 0.0);
    return uGlassMid + uGlassRight * bent.x + uGlassOut * bent.y + uGlassUp * high;
}
