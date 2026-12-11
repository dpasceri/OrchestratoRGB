"""OpenGL 4.6 on one chosen graphics card, with no window: EGL + GBM through ctypes.

Nothing here needs a desktop. A `Context` opens a card's render node and gives the
scenes what they draw with: programs (with `#include`), float textures, targets,
storage buffers, full-screen and instanced draws, compute dispatches, GPU timing
and a PNG readback. The window (`window.py`) hands the same context buffers the
compositor can show.
"""
import ctypes as C
import glob
import os
import re

# The system's own drawing libraries. Where they are not (not a Linux desktop)
# this file still loads: the calls below are None there, and a Context says why.
try:
    _egl = C.CDLL('libEGL.so.1')
    _gbm = C.CDLL('libgbm.so.1')
    _MISSING = None
except OSError as error:
    _egl = _gbm = None
    _MISSING = str(error)

_P, _I, _U, _F = C.c_void_p, C.c_int, C.c_uint, C.c_float


def _fn(lib, name, res, *args):
    if lib is None:
        return None
    f = getattr(lib, name)
    f.restype, f.argtypes = res, args
    return f


eglGetPlatformDisplay = _fn(_egl, 'eglGetPlatformDisplay', _P, _U, _P, _P)
eglInitialize = _fn(_egl, 'eglInitialize', _U, _P, C.POINTER(_I), C.POINTER(_I))
eglBindAPI = _fn(_egl, 'eglBindAPI', _U, _U)
eglCreateContext = _fn(_egl, 'eglCreateContext', _P, _P, _P, _P, C.POINTER(_I))
eglMakeCurrent = _fn(_egl, 'eglMakeCurrent', _U, _P, _P, _P, _P)
eglDestroyContext = _fn(_egl, 'eglDestroyContext', _U, _P, _P)
eglTerminate = _fn(_egl, 'eglTerminate', _U, _P)
eglGetProcAddress = _fn(_egl, 'eglGetProcAddress', _P, C.c_char_p)
eglQueryString = _fn(_egl, 'eglQueryString', C.c_char_p, _P, _I)
eglGetError = _fn(_egl, 'eglGetError', _I)

gbm_create_device = _fn(_gbm, 'gbm_create_device', _P, _I)
gbm_device_destroy = _fn(_gbm, 'gbm_device_destroy', None, _P)
gbm_bo_create = _fn(_gbm, 'gbm_bo_create', _P, _P, C.c_uint32, C.c_uint32, C.c_uint32, C.c_uint32)
gbm_bo_destroy = _fn(_gbm, 'gbm_bo_destroy', None, _P)
gbm_bo_get_fd = _fn(_gbm, 'gbm_bo_get_fd', _I, _P)
gbm_bo_get_stride = _fn(_gbm, 'gbm_bo_get_stride', C.c_uint32, _P)
gbm_bo_get_offset = _fn(_gbm, 'gbm_bo_get_offset', C.c_uint32, _P, _I)
gbm_bo_get_modifier = _fn(_gbm, 'gbm_bo_get_modifier', C.c_uint64, _P)
gbm_bo_get_plane_count = _fn(_gbm, 'gbm_bo_get_plane_count', _I, _P)

EGL_NONE, EGL_EXTENSIONS = 0x3038, 0x3055
EGL_OPENGL_API = 0x30A2
EGL_CONTEXT_MAJOR_VERSION, EGL_CONTEXT_MINOR_VERSION = 0x3098, 0x30FB
EGL_CONTEXT_OPENGL_PROFILE_MASK, EGL_CONTEXT_OPENGL_CORE_PROFILE_BIT = 0x30FD, 1
EGL_PLATFORM_GBM_KHR = 0x31D7
EGL_LINUX_DMA_BUF_EXT, EGL_LINUX_DRM_FOURCC_EXT = 0x3270, 0x3271
EGL_DMA_BUF_PLANE0_FD_EXT, EGL_DMA_BUF_PLANE0_OFFSET_EXT, EGL_DMA_BUF_PLANE0_PITCH_EXT = 0x3272, 0x3273, 0x3274
EGL_DMA_BUF_PLANE0_MODIFIER_LO_EXT, EGL_DMA_BUF_PLANE0_MODIFIER_HI_EXT = 0x3443, 0x3444
EGL_WIDTH, EGL_HEIGHT = 0x3057, 0x3056

GBM_BO_USE_SCANOUT, GBM_BO_USE_RENDERING = 1, 4


def fourcc(code):
    a, b, c, d = code.encode()
    return a | b << 8 | c << 16 | d << 24


# --- OpenGL names -----------------------------------------------------------
FRAGMENT_SHADER, VERTEX_SHADER, COMPUTE_SHADER = 0x8B30, 0x8B31, 0x91B9
COMPILE_STATUS, LINK_STATUS = 0x8B81, 0x8B82
TEXTURE_2D, TEXTURE_3D, TEXTURE0 = 0x0DE1, 0x806F, 0x84C0
TEXTURE_MAG_FILTER, TEXTURE_MIN_FILTER = 0x2800, 0x2801
TEXTURE_WRAP_S, TEXTURE_WRAP_T, TEXTURE_WRAP_R = 0x2802, 0x2803, 0x8072
NEAREST, LINEAR, LINEAR_MIPMAP_LINEAR = 0x2600, 0x2601, 0x2703
CLAMP_TO_EDGE, REPEAT, MIRRORED_REPEAT = 0x812F, 0x2901, 0x8370
RED, RG, RGB, RGBA = 0x1903, 0x8227, 0x1907, 0x1908
UNSIGNED_BYTE, FLOAT, HALF_FLOAT, UNSIGNED_INT = 0x1401, 0x1406, 0x140B, 0x1405
FRAMEBUFFER, COLOR_ATTACHMENT0, FRAMEBUFFER_COMPLETE = 0x8D40, 0x8CE0, 0x8CD5
COLOR_BUFFER_BIT, DEPTH_BUFFER_BIT = 0x4000, 0x0100
RENDERBUFFER, DEPTH_ATTACHMENT, DEPTH_COMPONENT32F = 0x8D41, 0x8D00, 0x8CAC
READ_FRAMEBUFFER, DRAW_FRAMEBUFFER = 0x8CA8, 0x8CA9
DEPTH_TEST, LESS, LEQUAL, MULTISAMPLE, SAMPLE_ALPHA_TO_COVERAGE = 0x0B71, 0x0201, 0x0203, 0x809D, 0x809E
BLEND, SCISSOR_TEST, PROGRAM_POINT_SIZE = 0x0BE2, 0x0C11, 0x8642
ZERO, ONE, SRC_ALPHA, ONE_MINUS_SRC_ALPHA, ONE_MINUS_SRC_COLOR = 0, 1, 0x0302, 0x0303, 0x0301
FUNC_ADD, MIN, MAX = 0x8006, 0x8007, 0x8008
POINTS, LINES, TRIANGLES, TRIANGLE_STRIP = 0, 1, 4, 5
SHADER_STORAGE_BUFFER, DYNAMIC_DRAW = 0x90D2, 0x88E8
ALL_BARRIER_BITS = 0xFFFFFFFF
READ_ONLY, WRITE_ONLY, READ_WRITE = 0x88B8, 0x88B9, 0x88BA
TIME_ELAPSED, QUERY_RESULT = 0x88BF, 0x8866
SYNC_GPU_COMMANDS_COMPLETE, SYNC_FLUSH_COMMANDS_BIT = 0x9117, 1
PACK_ALIGNMENT, UNPACK_ALIGNMENT = 0x0D05, 0x0CF5
NUM_EXTENSIONS, EXTENSIONS, RENDERER, VERSION = 0x821D, 0x1F03, 0x1F01, 0x1F02

# name -> (internal format, upload format, upload type, bytes per pixel of an upload)
FORMATS = {
    'r8': (0x8229, RED, UNSIGNED_BYTE, 1), 'rg8': (0x822B, RG, UNSIGNED_BYTE, 2),
    'rgba8': (0x8058, RGBA, UNSIGNED_BYTE, 4),
    'r16f': (0x822D, RED, FLOAT, 4), 'rg16f': (0x822F, RG, FLOAT, 8), 'rgba16f': (0x881A, RGBA, FLOAT, 16),
    'r32f': (0x822E, RED, FLOAT, 4), 'rg32f': (0x8230, RG, FLOAT, 8), 'rgba32f': (0x8814, RGBA, FLOAT, 16),
    'r11g11b10f': (0x8C3A, RGB, FLOAT, 12), 'rgb10a2': (0x8059, RGBA, UNSIGNED_BYTE, 4),
    'rgba16': (0x805B, RGBA, 0x1403, 8),
}
_FILTERS = {'nearest': (NEAREST, NEAREST), 'linear': (LINEAR, LINEAR), 'mipmap': (LINEAR_MIPMAP_LINEAR, LINEAR)}
_WRAPS = {'clamp': CLAMP_TO_EDGE, 'repeat': REPEAT, 'mirror': MIRRORED_REPEAT}
_BLENDS = {'add': (FUNC_ADD, ONE, ONE), 'alpha': (FUNC_ADD, SRC_ALPHA, ONE_MINUS_SRC_ALPHA),
           'premul': (FUNC_ADD, ONE, ONE_MINUS_SRC_ALPHA), 'screen': (FUNC_ADD, ONE, ONE_MINUS_SRC_COLOR),
           'max': (MAX, ONE, ONE), 'min': (MIN, ONE, ONE)}

_CP = C.c_char_p
_SIZE = C.c_ssize_t
_GL = {  # the calls this module makes: name -> (result, arguments)
    'glGetString': (_CP, [_U]), 'glGetStringi': (_CP, [_U, _U]), 'glGetIntegerv': (None, [_U, C.POINTER(_I)]),
    'glGetError': (_U, []), 'glEnable': (None, [_U]), 'glDisable': (None, [_U]),
    'glViewport': (None, [_I] * 4), 'glScissor': (None, [_I] * 4),
    'glClearColor': (None, [_F] * 4), 'glClear': (None, [_U]),
    'glBlendFunc': (None, [_U, _U]), 'glBlendEquation': (None, [_U]),
    'glCreateShader': (_U, [_U]), 'glShaderSource': (None, [_U, _I, C.POINTER(_CP), C.POINTER(_I)]),
    'glCompileShader': (None, [_U]), 'glGetShaderiv': (None, [_U, _U, C.POINTER(_I)]),
    'glGetShaderInfoLog': (None, [_U, _I, C.POINTER(_I), _CP]), 'glDeleteShader': (None, [_U]),
    'glCreateProgram': (_U, []), 'glAttachShader': (None, [_U, _U]), 'glLinkProgram': (None, [_U]),
    'glGetProgramiv': (None, [_U, _U, C.POINTER(_I)]), 'glGetProgramInfoLog': (None, [_U, _I, C.POINTER(_I), _CP]),
    'glUseProgram': (None, [_U]), 'glDeleteProgram': (None, [_U]), 'glGetUniformLocation': (_I, [_U, _CP]),
    'glUniform1i': (None, [_I, _I]), 'glUniform1f': (None, [_I, _F]), 'glUniform2f': (None, [_I, _F, _F]),
    'glUniform3f': (None, [_I, _F, _F, _F]), 'glUniform4f': (None, [_I, _F, _F, _F, _F]),
    'glUniform1fv': (None, [_I, _I, _P]), 'glUniform2fv': (None, [_I, _I, _P]),
    'glUniform3fv': (None, [_I, _I, _P]), 'glUniform4fv': (None, [_I, _I, _P]),
    'glUniform1iv': (None, [_I, _I, _P]), 'glUniformMatrix3fv': (None, [_I, _I, C.c_ubyte, _P]),
    'glUniformMatrix4fv': (None, [_I, _I, C.c_ubyte, _P]),
    'glGenTextures': (None, [_I, C.POINTER(_U)]), 'glDeleteTextures': (None, [_I, C.POINTER(_U)]),
    'glBindTexture': (None, [_U, _U]), 'glActiveTexture': (None, [_U]),
    'glTexStorage2D': (None, [_U, _I, _U, _I, _I]), 'glTexStorage3D': (None, [_U, _I, _U, _I, _I, _I]),
    'glTexSubImage2D': (None, [_U, _I, _I, _I, _I, _I, _U, _U, _P]),
    'glTexSubImage3D': (None, [_U, _I, _I, _I, _I, _I, _I, _I, _U, _U, _P]),
    'glTexParameteri': (None, [_U, _U, _I]), 'glGenerateMipmap': (None, [_U]),
    'glPixelStorei': (None, [_U, _I]),
    'glBindImageTexture': (None, [_U, _U, _I, C.c_ubyte, _I, _U, _U]),
    'glGenFramebuffers': (None, [_I, C.POINTER(_U)]), 'glDeleteFramebuffers': (None, [_I, C.POINTER(_U)]),
    'glBindFramebuffer': (None, [_U, _U]), 'glFramebufferTexture2D': (None, [_U, _U, _U, _U, _I]),
    'glCheckFramebufferStatus': (_U, [_U]), 'glDrawBuffers': (None, [_I, C.POINTER(_U)]),
    'glGenRenderbuffers': (None, [_I, C.POINTER(_U)]), 'glDeleteRenderbuffers': (None, [_I, C.POINTER(_U)]),
    'glBindRenderbuffer': (None, [_U, _U]), 'glRenderbufferStorageMultisample': (None, [_U, _I, _U, _I, _I]),
    'glFramebufferRenderbuffer': (None, [_U, _U, _U, _U]),
    'glBlitFramebuffer': (None, [_I] * 8 + [_U, _U]),
    'glDepthFunc': (None, [_U]), 'glDepthMask': (None, [C.c_ubyte]), 'glClearDepth': (None, [C.c_double]),
    'glReadBuffer': (None, [_U]), 'glReadPixels': (None, [_I, _I, _I, _I, _U, _U, _P]),
    'glGenVertexArrays': (None, [_I, C.POINTER(_U)]), 'glBindVertexArray': (None, [_U]),
    'glGenBuffers': (None, [_I, C.POINTER(_U)]), 'glDeleteBuffers': (None, [_I, C.POINTER(_U)]),
    'glBindBuffer': (None, [_U, _U]), 'glBufferData': (None, [_U, _SIZE, _P, _U]),
    'glBufferSubData': (None, [_U, _SIZE, _SIZE, _P]), 'glBindBufferBase': (None, [_U, _U, _U]),
    'glDrawArrays': (None, [_U, _I, _I]), 'glDrawArraysInstanced': (None, [_U, _I, _I, _I]),
    'glDispatchCompute': (None, [_U, _U, _U]), 'glMemoryBarrier': (None, [_U]),
    'glFlush': (None, []), 'glFinish': (None, []),
    'glFenceSync': (_P, [_U, _U]), 'glClientWaitSync': (_U, [_P, _U, C.c_uint64]), 'glDeleteSync': (None, [_P]),
    'glGenQueries': (None, [_I, C.POINTER(_U)]), 'glBeginQuery': (None, [_U, _U]), 'glEndQuery': (None, [_U]),
    'glGetQueryObjectui64v': (None, [_U, _U, C.POINTER(C.c_uint64)]),
    'glEGLImageTargetTexStorageEXT': (None, [_U, _P, _P]), 'glEGLImageTargetTexture2DOES': (None, [_U, _P]),
}


class _Calls:
    """The GL entry points, looked up through EGL the first time each is used."""

    def __getattr__(self, name):
        result, arguments = _GL[name]
        address = eglGetProcAddress(name.encode())
        if not address:
            raise RuntimeError(f"this driver has no {name}")
        call = C.CFUNCTYPE(result, *arguments)(address)
        setattr(self, name, call)
        return call


gl = _Calls()


class ShaderError(Exception):
    pass


def cards():
    """The graphics cards' render nodes: [(render node, PCI address, drives a screen)].
    The card the PC booted its picture on counts as driving a screen even while no
    socket reads 'connected': a sleeping monitor drops off its socket, and the
    desktop still draws on that card."""
    found = []
    for node in sorted(glob.glob('/sys/class/drm/renderD*')):
        device = os.path.realpath(os.path.join(node, 'device'))
        try:
            with open(os.path.join(device, 'boot_vga')) as text:
                screen = text.read().strip() == '1'
        except OSError:
            screen = False
        for status in glob.glob(os.path.join(device, 'drm', 'card*', 'card*-*', 'status')):
            try:
                with open(status) as text:
                    screen |= text.read().strip() == 'connected'
            except OSError:
                pass
        found.append(('/dev/dri/' + os.path.basename(node), os.path.basename(device), screen))
    return found


def pick_card(want='spare'):
    """A render node by wish: a path, a PCI address, 'screen' (the card a monitor is
    on) or 'spare' (the least busy card without one, so previews never slow the desk)."""
    nodes = cards()
    if not nodes:
        raise RuntimeError("no graphics card render node under /dev/dri")
    for node, pci, _ in nodes:
        if want in (node, pci):
            return node
    if want.startswith('/dev/'):
        return want
    with_screen = [n for n in nodes if n[2]]
    if want == 'screen':
        return (with_screen or nodes)[0][0]
    spare = [n for n in nodes if not n[2]] or nodes

    def busy(entry):
        try:
            with open(f'/sys/bus/pci/devices/{entry[1]}/gpu_busy_percent') as text:
                return int(text.read())
        except (OSError, ValueError):
            return 0
    return min(spare, key=busy)[0]


class Texture:
    def __init__(self, ident, w, h, fmt, levels=1, depth=0):
        self.id, self.w, self.h, self.fmt, self.levels, self.depth = ident, w, h, fmt, levels, depth
        self.kind = TEXTURE_3D if depth else TEXTURE_2D

    def mipmaps(self):
        gl.glBindTexture(self.kind, self.id)
        gl.glGenerateMipmap(self.kind)

    def write(self, data):
        """Replace the whole top level from bytes (floats for the float formats)."""
        _, upload, kind, _ = FORMATS[self.fmt]
        gl.glPixelStorei(UNPACK_ALIGNMENT, 1)
        gl.glBindTexture(self.kind, self.id)
        raw = (C.c_char * len(data)).from_buffer_copy(data)
        if self.depth:
            gl.glTexSubImage3D(self.kind, 0, 0, 0, 0, self.w, self.h, self.depth, upload, kind, raw)
        else:
            gl.glTexSubImage2D(self.kind, 0, 0, 0, self.w, self.h, upload, kind, raw)

    def delete(self):
        gl.glDeleteTextures(1, C.byref(_U(self.id)))


class Target:
    """Textures a draw writes into. `tex` is the first; `textures` holds them all.
    A multisampled target has no textures (resolve it into a plain one to read it)."""

    def __init__(self, fbo, textures, w, h, renderbuffers=(), samples=0, depth=False):
        self.fbo, self.textures, self.w, self.h = fbo, textures, w, h
        self.tex = textures[0] if textures else None
        self.renderbuffers, self.samples, self.depth = list(renderbuffers), samples, depth

    def delete(self):
        gl.glDeleteFramebuffers(1, C.byref(_U(self.fbo)))
        for texture in self.textures:
            texture.delete()
        for ident in self.renderbuffers:
            gl.glDeleteRenderbuffers(1, C.byref(_U(ident)))


class Pair:
    """Two matching targets for feedback: draw into `back` reading `front`, then swap."""

    def __init__(self, a, b):
        self.front, self.back = a, b

    @property
    def tex(self):
        return self.front.tex

    def swap(self):
        self.front, self.back = self.back, self.front

    def delete(self):
        self.front.delete()
        self.back.delete()


class Buffer:
    """A storage buffer a shader reads as `layout(std430, binding = N) buffer`."""

    def __init__(self, ident, size):
        self.id, self.size = ident, size

    def write(self, data, offset=0):
        raw = (C.c_char * len(data)).from_buffer_copy(data)
        gl.glBindBuffer(SHADER_STORAGE_BUFFER, self.id)
        gl.glBufferSubData(SHADER_STORAGE_BUFFER, offset, len(data), raw)

    def delete(self):
        gl.glDeleteBuffers(1, C.byref(_U(self.id)))


class Program:
    def __init__(self, ident, label):
        self.id, self.label, self._where = ident, label, {}

    def where(self, name):
        if name not in self._where:
            self._where[name] = gl.glGetUniformLocation(self.id, name.encode())
        return self._where[name]

    def delete(self):
        gl.glDeleteProgram(self.id)


_FULLSCREEN = """
out vec2 uv;
void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    uv = p;
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
"""
_INCLUDE = re.compile(r'^[ \t]*#include[ \t]+"([^"]+)"[ \t]*$', re.M)


class Context:
    """One card, one GL 4.6 core context, current on the calling thread."""

    def __init__(self, card='spare', include_dirs=()):
        if _MISSING:
            raise RuntimeError(f"this machine has nothing to draw with: {_MISSING}")
        self.node = pick_card(card)
        self._fd = os.open(self.node, os.O_RDWR | os.O_CLOEXEC)
        self.gbm = gbm_create_device(self._fd)
        if not self.gbm:
            raise RuntimeError(f"cannot open {self.node} for drawing")
        self.display = eglGetPlatformDisplay(EGL_PLATFORM_GBM_KHR, self.gbm, None)
        major, minor = _I(), _I()
        if not self.display or not eglInitialize(self.display, C.byref(major), C.byref(minor)):
            raise RuntimeError(f"EGL would not start on {self.node} (error {eglGetError():#x})")
        eglBindAPI(EGL_OPENGL_API)
        wish = (_I * 7)(EGL_CONTEXT_MAJOR_VERSION, 4, EGL_CONTEXT_MINOR_VERSION, 6,
                        EGL_CONTEXT_OPENGL_PROFILE_MASK, EGL_CONTEXT_OPENGL_CORE_PROFILE_BIT, EGL_NONE)
        self.context = eglCreateContext(self.display, None, None, wish)
        if not self.context or not eglMakeCurrent(self.display, None, None, self.context):
            raise RuntimeError(f"no OpenGL 4.6 context on {self.node} (error {eglGetError():#x})")
        self.include_dirs = [os.path.join(os.path.dirname(os.path.abspath(__file__)), 'glsl'), *include_dirs]
        self.renderer = (gl.glGetString(RENDERER) or b'?').decode()
        self.version = (gl.glGetString(VERSION) or b'?').decode()
        count = _I()
        gl.glGetIntegerv(NUM_EXTENSIONS, C.byref(count))
        self.extensions = {gl.glGetStringi(EXTENSIONS, i).decode() for i in range(count.value)}
        self.egl_extensions = set((eglQueryString(self.display, EGL_EXTENSIONS) or b'').decode().split())
        vao = _U()
        gl.glGenVertexArrays(1, C.byref(vao))
        gl.glBindVertexArray(vao.value)
        gl.glEnable(PROGRAM_POINT_SIZE)
        gl.glPixelStorei(PACK_ALIGNMENT, 1)
        self._query = None
        self._images = []

    # --- shaders ------------------------------------------------------------
    def source(self, name, extra_dirs=()):
        """A shader file's text with its `#include "x"` lines pasted in. Returns the
        text and the list of files, whose positions `#line` numbers point back at."""
        files = []

        def find(wanted, beside):
            for folder in [beside, *extra_dirs, *self.include_dirs]:
                path = os.path.join(folder, wanted) if folder else wanted
                if os.path.isfile(path):
                    return os.path.abspath(path)
            raise ShaderError(f'#include "{wanted}" not found (looked beside the shader, then in '
                              f'{[*extra_dirs, *self.include_dirs]})')

        def load(path, stack):
            if path in stack:
                raise ShaderError(f"{path} includes itself")
            if path in files:
                return ''                     # each file is pasted once
            files.append(path)
            index = len(files) - 1
            out = [f'#line 1 {index}']
            with open(path) as text:
                lines = text.read().split('\n')
            for number, line in enumerate(lines, 1):
                match = _INCLUDE.match(line)
                if match:
                    out.append(load(find(match.group(1), os.path.dirname(path)), stack + [path]))
                    out.append(f'#line {number + 1} {index}')
                else:
                    out.append(line)
            return '\n'.join(out)

        return load(find(name, ''), []), files

    def _compile(self, kind, text, files, label, defines):
        head = '#version 460 core\n' + ''.join(f'#define {k} {v}\n' for k, v in (defines or {}).items())
        shader = gl.glCreateShader(kind)
        raw = C.c_char_p((head + text).encode())
        gl.glShaderSource(shader, 1, C.byref(raw), None)
        gl.glCompileShader(shader)
        ok = _I()
        gl.glGetShaderiv(shader, COMPILE_STATUS, C.byref(ok))
        if not ok.value:
            log = C.create_string_buffer(16384)
            gl.glGetShaderInfoLog(shader, len(log), None, log)
            gl.glDeleteShader(shader)

            def named(match):
                index = int(match.group(1))
                return (os.path.basename(files[index]) if index < len(files) else '?') + ':' + match.group(2) + '('
            raise ShaderError(f"{label}:\n" + re.sub(r'\b(\d+):(\d+)\(', named, log.value.decode(errors='replace')))
        return shader

    def program(self, fs=None, vs=None, cs=None, defines=None, dirs=()):
        """Build a program from shader FILES (found beside each other, in `dirs`, then in
        the shared glsl folder). `fs` alone draws a full-screen picture with `in vec2 uv`
        running 0..1 from the bottom left. `cs` alone is a compute program."""
        stages, label = [], fs or cs
        if cs:
            stages.append((COMPUTE_SHADER, *self.source(cs, dirs)))
        else:
            stages.append((VERTEX_SHADER, *(self.source(vs, dirs) if vs else (_FULLSCREEN, []))))
            stages.append((FRAGMENT_SHADER, *self.source(fs, dirs)))
        ident = gl.glCreateProgram()
        shaders = [self._compile(kind, text, files, label, defines) for kind, text, files in stages]
        for shader in shaders:
            gl.glAttachShader(ident, shader)
        gl.glLinkProgram(ident)
        for shader in shaders:
            gl.glDeleteShader(shader)
        ok = _I()
        gl.glGetProgramiv(ident, LINK_STATUS, C.byref(ok))
        if not ok.value:
            log = C.create_string_buffer(16384)
            gl.glGetProgramInfoLog(ident, len(log), None, log)
            raise ShaderError(f"{label} (link):\n{log.value.decode(errors='replace')}")
        return Program(ident, label)

    # --- textures, targets, buffers ------------------------------------------
    def texture(self, w, h, fmt='rgba16f', mips=False, filter=None, wrap='clamp', data=None, depth=0):
        """A texture. `mips=True` gives it a full mip chain (call .mipmaps() after
        drawing into it). `depth` > 0 makes it a 3D texture."""
        levels = max(w, h, depth).bit_length() if mips else 1
        ident = _U()
        gl.glGenTextures(1, C.byref(ident))
        texture = Texture(ident.value, w, h, fmt, levels, depth)
        gl.glBindTexture(texture.kind, ident.value)
        if depth:
            gl.glTexStorage3D(TEXTURE_3D, levels, FORMATS[fmt][0], w, h, depth)
        else:
            gl.glTexStorage2D(TEXTURE_2D, levels, FORMATS[fmt][0], w, h)
        low, high = _FILTERS[filter or ('mipmap' if mips else 'linear')]
        gl.glTexParameteri(texture.kind, TEXTURE_MIN_FILTER, low)
        gl.glTexParameteri(texture.kind, TEXTURE_MAG_FILTER, high)
        for axis in (TEXTURE_WRAP_S, TEXTURE_WRAP_T, TEXTURE_WRAP_R)[:3 if depth else 2]:
            gl.glTexParameteri(texture.kind, axis, _WRAPS[wrap])
        if data is not None:
            texture.write(data)
            if mips:
                texture.mipmaps()
        return texture

    def _renderbuffer(self, w, h, internal, samples, attachment):
        ident = _U()
        gl.glGenRenderbuffers(1, C.byref(ident))
        gl.glBindRenderbuffer(RENDERBUFFER, ident.value)
        gl.glRenderbufferStorageMultisample(RENDERBUFFER, samples, internal, w, h)
        gl.glFramebufferRenderbuffer(FRAMEBUFFER, attachment, RENDERBUFFER, ident.value)
        return ident.value

    def _framebuffer(self, textures, w=None, h=None, formats=(), samples=0, depth=False):
        w, h = (textures[0].w, textures[0].h) if textures else (w, h)
        fbo = _U()
        gl.glGenFramebuffers(1, C.byref(fbo))
        gl.glBindFramebuffer(FRAMEBUFFER, fbo.value)
        for i, texture in enumerate(textures):
            gl.glFramebufferTexture2D(FRAMEBUFFER, COLOR_ATTACHMENT0 + i, TEXTURE_2D, texture.id, 0)
        held = [self._renderbuffer(w, h, FORMATS[f][0], samples, COLOR_ATTACHMENT0 + i)
                for i, f in enumerate(formats)] if samples else []
        if depth:
            held.append(self._renderbuffer(w, h, DEPTH_COMPONENT32F, samples, DEPTH_ATTACHMENT))
        outputs = len(textures) or len(formats)
        gl.glDrawBuffers(outputs, (_U * outputs)(*[COLOR_ATTACHMENT0 + i for i in range(outputs)]))
        status = gl.glCheckFramebufferStatus(FRAMEBUFFER)
        if status != FRAMEBUFFER_COMPLETE:
            raise RuntimeError(f"this card cannot draw into {[t.fmt for t in textures] or list(formats)} "
                               f"(status {status:#x})")
        return Target(fbo.value, textures, w, h, held, samples, depth)

    def target(self, w, h, fmt='rgba16f', mips=False, filter=None, wrap='clamp', depth=False, samples=0):
        """Something to draw into. `fmt` may be a list for several outputs at once.
        depth=True adds a depth buffer (for draws with depth='test'). samples=4 (or 2, 8)
        makes it multisampled for smooth geometry edges: it then has no texture of its
        own, so finish with resolve() into a plain target."""
        formats = [fmt] if isinstance(fmt, str) else list(fmt)
        if samples:
            return self._framebuffer([], w, h, formats, samples, depth)
        return self._framebuffer([self.texture(w, h, f, mips, filter, wrap) for f in formats], depth=depth)

    def resolve(self, source, target):
        """Average a multisampled target's samples into a plain target of the same size."""
        gl.glBindFramebuffer(READ_FRAMEBUFFER, source.fbo)
        gl.glBindFramebuffer(DRAW_FRAMEBUFFER, target.fbo)
        gl.glDisable(SCISSOR_TEST)
        gl.glBlitFramebuffer(0, 0, source.w, source.h, 0, 0, target.w, target.h, COLOR_BUFFER_BIT, NEAREST)

    def pair(self, w, h, fmt='rgba16f', filter=None, wrap='clamp'):
        """Two targets for a picture that feeds on its own last frame."""
        made = Pair(self.target(w, h, fmt, False, filter, wrap), self.target(w, h, fmt, False, filter, wrap))
        for target in (made.front, made.back):
            self.clear(target)
        return made

    def buffer(self, size=0, data=None):
        ident = _U()
        gl.glGenBuffers(1, C.byref(ident))
        gl.glBindBuffer(SHADER_STORAGE_BUFFER, ident.value)
        raw = (C.c_char * len(data)).from_buffer_copy(data) if data is not None else None
        size = len(data) if data is not None else size
        gl.glBufferData(SHADER_STORAGE_BUFFER, size, raw, DYNAMIC_DRAW)
        return Buffer(ident.value, size)

    def dmabuf_target(self, w, h, code='XR30'):
        """A target the compositor can put on the screen: its pixels live in a buffer
        both sides share. Returns the target and what the compositor needs to import
        it (file descriptor, stride, offset, format, modifier)."""
        bo = gbm_bo_create(self.gbm, w, h, fourcc(code), GBM_BO_USE_SCANOUT | GBM_BO_USE_RENDERING)
        if not bo:
            raise RuntimeError(f"this card has no {code} screen buffers at {w}x{h}")
        if gbm_bo_get_plane_count(bo) != 1:
            raise RuntimeError(f"{code} came back with more than one plane")
        fd, stride, offset = gbm_bo_get_fd(bo), gbm_bo_get_stride(bo), gbm_bo_get_offset(bo, 0)
        modifier = gbm_bo_get_modifier(bo)
        wish = [EGL_WIDTH, w, EGL_HEIGHT, h, EGL_LINUX_DRM_FOURCC_EXT, fourcc(code),
                EGL_DMA_BUF_PLANE0_FD_EXT, fd, EGL_DMA_BUF_PLANE0_OFFSET_EXT, offset,
                EGL_DMA_BUF_PLANE0_PITCH_EXT, stride]
        if modifier != 0x00ffffffffffffff:      # DRM_FORMAT_MOD_INVALID: the driver named none
            wish += [EGL_DMA_BUF_PLANE0_MODIFIER_LO_EXT, modifier & 0xffffffff,
                     EGL_DMA_BUF_PLANE0_MODIFIER_HI_EXT, modifier >> 32]
        create = C.CFUNCTYPE(_P, _P, _P, _U, _P, C.POINTER(_I))(eglGetProcAddress(b'eglCreateImageKHR'))
        image = create(self.display, None, EGL_LINUX_DMA_BUF_EXT, None, (_I * (len(wish) + 1))(*wish, EGL_NONE))
        if not image:
            raise RuntimeError(f"EGL would not wrap the {code} buffer (error {eglGetError():#x})")
        ident = _U()
        gl.glGenTextures(1, C.byref(ident))
        gl.glBindTexture(TEXTURE_2D, ident.value)
        if 'GL_EXT_EGL_image_storage' in self.extensions:
            gl.glEGLImageTargetTexStorageEXT(TEXTURE_2D, image, None)
        else:
            gl.glEGLImageTargetTexture2DOES(TEXTURE_2D, image)
        gl.glTexParameteri(TEXTURE_2D, TEXTURE_MIN_FILTER, NEAREST)
        gl.glTexParameteri(TEXTURE_2D, TEXTURE_MAG_FILTER, NEAREST)
        target = self._framebuffer([Texture(ident.value, w, h, code)])
        self._images.append((image, bo))          # keep both alive as long as the context
        return target, {'fd': fd, 'stride': stride, 'offset': offset, 'format': fourcc(code),
                        'modifier': modifier, 'width': w, 'height': h}

    # --- drawing ------------------------------------------------------------
    def _uniforms(self, program, uniforms):
        unit = 0
        for name, value in (uniforms or {}).items():
            where = program.where(name)
            if where < 0:
                continue                      # the shader does not use it
            if isinstance(value, (Target, Pair)):
                value = value.tex
            if isinstance(value, Texture):
                gl.glActiveTexture(TEXTURE0 + unit)
                gl.glBindTexture(value.kind, value.id)
                gl.glUniform1i(where, unit)
                unit += 1
            elif isinstance(value, bool) or isinstance(value, int):
                gl.glUniform1i(where, int(value))
            elif isinstance(value, float):
                gl.glUniform1f(where, value)
            elif isinstance(value, tuple) and value and isinstance(value[0], str):
                kind, numbers = value            # ('3fv', [x, y, z, x, y, z, ...]) and friends
                size = {'1fv': 1, '2fv': 2, '3fv': 3, '4fv': 4, '1iv': 1, 'mat3': 9, 'mat4': 16}[kind]
                if kind == '1iv':
                    gl.glUniform1iv(where, len(numbers), (_I * len(numbers))(*numbers))
                    continue
                raw = (_F * len(numbers))(*numbers)
                if kind.startswith('mat'):
                    getattr(gl, 'glUniformMatrix3fv' if kind == 'mat3' else 'glUniformMatrix4fv')(
                        where, len(numbers) // size, 0, raw)
                else:
                    getattr(gl, 'glUniform' + kind)(where, len(numbers) // size, raw)
            else:
                numbers = [float(x) for x in value]
                (gl.glUniform1f, gl.glUniform2f, gl.glUniform3f, gl.glUniform4f)[len(numbers) - 1](where, *numbers)

    def _aim(self, target, blend, viewport, depth=None, coverage=False):
        gl.glBindFramebuffer(FRAMEBUFFER, target.fbo)
        gl.glViewport(*(viewport or (0, 0, target.w, target.h)))
        if depth and target.depth:
            gl.glEnable(DEPTH_TEST)
            gl.glDepthFunc(LEQUAL)
            gl.glDepthMask(1 if depth == 'test' else 0)
        else:
            gl.glDisable(DEPTH_TEST)
        (gl.glEnable if coverage and target.samples else gl.glDisable)(SAMPLE_ALPHA_TO_COVERAGE)
        if blend:
            equation, source, dest = _BLENDS[blend]
            gl.glEnable(BLEND)
            gl.glBlendEquation(equation)
            gl.glBlendFunc(source, dest)
        else:
            gl.glDisable(BLEND)

    def _bind(self, buffers):
        for binding, buffer in (buffers or {}).items():
            gl.glBindBufferBase(SHADER_STORAGE_BUFFER, binding, buffer.id)

    def clear(self, target, color=(0.0, 0.0, 0.0, 0.0)):
        """Fill a target with one colour (and reset its depth buffer to 'far')."""
        gl.glBindFramebuffer(FRAMEBUFFER, target.fbo)
        gl.glDisable(SCISSOR_TEST)
        gl.glClearColor(*color)
        gl.glDepthMask(1)
        gl.glClearDepth(1.0)
        gl.glClear(COLOR_BUFFER_BIT | (DEPTH_BUFFER_BIT if target.depth else 0))

    def draw(self, program, target, uniforms=None, blend=None, viewport=None, buffers=None, depth=None):
        """Run a full-screen program into a target. blend: None (replace), 'add',
        'alpha', 'premul', 'screen', 'max' or 'min'."""
        self._aim(target, blend, viewport, depth)
        gl.glUseProgram(program.id)
        self._uniforms(program, uniforms)
        self._bind(buffers)
        gl.glDrawArrays(TRIANGLES, 0, 3)

    def draw_instances(self, program, target, instances, vertices=4, shape='strip', uniforms=None,
                       blend='add', viewport=None, buffers=None, depth=None, coverage=False):
        """Draw `instances` copies of a small shape whose vertex shader places each one
        from gl_InstanceID and gl_VertexID (reading storage buffers or textures).
        shape: 'strip' (a triangle strip: 4 vertices = a quad, more = a ribbon),
        'triangles', 'lines' or 'points'. depth: None (off), 'test' (hide what is behind
        and write depth) or 'read' (hide behind what is already drawn, write nothing);
        the target needs depth=True. coverage=True turns a fragment's alpha into
        smooth edges on a multisampled target (no sorting needed)."""
        self._aim(target, blend, viewport, depth, coverage)
        gl.glUseProgram(program.id)
        self._uniforms(program, uniforms)
        self._bind(buffers)
        kind = {'strip': TRIANGLE_STRIP, 'triangles': TRIANGLES, 'lines': LINES, 'points': POINTS}[shape]
        gl.glDrawArraysInstanced(kind, 0, vertices, instances)

    def compute(self, program, groups, uniforms=None, buffers=None, images=None):
        """Dispatch a compute program. images: {unit: (texture, 'r' | 'w' | 'rw')}."""
        gl.glUseProgram(program.id)
        self._uniforms(program, uniforms)
        self._bind(buffers)
        for unit, (texture, access) in (images or {}).items():
            if isinstance(texture, (Target, Pair)):
                texture = texture.tex
            gl.glBindImageTexture(unit, texture.id, 0, 1 if texture.depth else 0, 0,
                                  {'r': READ_ONLY, 'w': WRITE_ONLY, 'rw': READ_WRITE}[access],
                                  FORMATS[texture.fmt][0])
        x, y, z = (*groups, 1, 1)[:3]
        gl.glDispatchCompute(x, y, z)
        gl.glMemoryBarrier(ALL_BARRIER_BITS)

    # --- measuring and reading back -------------------------------------------
    def finish(self):
        gl.glFinish()

    def flush(self):
        gl.glFlush()

    def timed(self, work):
        """Run work() and return the milliseconds the card spent on it."""
        if self._query is None:
            ident = _U()
            gl.glGenQueries(1, C.byref(ident))
            self._query = ident.value
        gl.glBeginQuery(TIME_ELAPSED, self._query)
        work()
        gl.glEndQuery(TIME_ELAPSED)
        spent = C.c_uint64()
        gl.glGetQueryObjectui64v(self._query, QUERY_RESULT, C.byref(spent))
        return spent.value / 1e6

    def pixels(self, target, rect=None):
        """A target's first texture as RGBA8 bytes, top row first, plus its size."""
        x, y, w, h = rect or (0, 0, target.w, target.h)
        raw = C.create_string_buffer(w * h * 4)
        gl.glBindFramebuffer(FRAMEBUFFER, target.fbo)
        gl.glReadBuffer(COLOR_ATTACHMENT0)
        gl.glReadPixels(x, y, w, h, RGBA, UNSIGNED_BYTE, raw)
        row, data = w * 4, raw.raw              # .raw copies the whole buffer: take it once
        return b''.join(data[i:i + row] for i in range((h - 1) * row, -1, -row)), (w, h)

    def errors(self):
        found = []
        while (code := gl.glGetError()):
            found.append(hex(code))
            if len(found) > 16:
                break
        return found

    def close(self):
        eglMakeCurrent(self.display, None, None, None)
        eglDestroyContext(self.display, self.context)
        eglTerminate(self.display)
        gbm_device_destroy(self.gbm)
        os.close(self._fd)
