// A firefly as sim.comp keeps it (see there for what each number is).
#ifndef FIREFLY_FLIES
#define FIREFLY_FLIES
struct Fly { vec4 pos; vec4 vel; vec4 lamp; vec4 home; vec4 more; };
layout(std430, binding = 0) readonly buffer Flies { Fly flies[]; };
vec3 flyWorld(Fly f) { return vec3(f.pos.x, ground(f.pos.x, f.pos.z) + f.pos.y, f.pos.z); }
#endif
