"""The fence round a file that only draws: what such a file may be made of.

Some pictures of the deck are drawn by a file that whoever redraws them changes alone
(orchestratorgb/devices/deck/dictation_art.py, the themes' deck_wallpaper.py). Such a
file imports math, Pillow's parts that draw and the glass's boxes and nothing else, opens
nothing and starts nothing. faults() says, in words, what in a source is more than that:
[] for a file that only draws. The tests of those files hold them to it
(tests/test_dictation_art.py, tests/wallpaper_art.py).

The fence is a list of what may be used, not of what may not. A name a drawing needs
that MAY has not is added here by whoever keeps the fence, never reached another way.

A theme written on the room (docs/THEMES.md, the room table) draws its glass where the
glass stands among the lights, by the mathematics its lights go by. Its file may take two
things more, and only when its test says so (faults(..., room=True)): the room's table,
to read and to ask for the screens (`from .. import room`: ROOM), and names of the
theme's own field.py (`from .field import ...`), the file its lights and its wallpaper
ask too, which is code like its look.py and is held by the theme's own tests, not by
this fence.
"""
import ast

# -- the fence: what a file that only draws may be made of -------------------------------
# What may be taken from each module the file imports, by the name it is imported under.
# None: anything (math has numbers and functions of numbers, and nothing else). A module of
# Pillow's carries more than what draws (Image has os, sys and io in it; every one of them has
# the others), so each is held to the names that draw, and a module is only ever used as
# `module.name`: never handed on, kept under another name or looked into.
MAY = {
    'math': None,
    'glass': {'W', 'H', 'SCREEN', 'CELL', 'KEY_X0', 'KEY_Y0', 'key_box'},
    'Image': {'new', 'composite', 'blend', 'merge', 'alpha_composite', 'linear_gradient', 'radial_gradient',
              'Resampling', 'Transpose', 'Transform', 'BICUBIC', 'BILINEAR', 'LANCZOS', 'BOX', 'HAMMING',
              'FLIP_LEFT_RIGHT', 'FLIP_TOP_BOTTOM', 'ROTATE_90', 'ROTATE_180', 'ROTATE_270', 'AFFINE'},
    'ImageDraw': {'Draw'},
    'ImageFilter': {'GaussianBlur', 'BoxBlur', 'UnsharpMask', 'Kernel', 'RankFilter', 'MedianFilter', 'MinFilter',
                    'MaxFilter', 'ModeFilter', 'BLUR', 'CONTOUR', 'DETAIL', 'EDGE_ENHANCE', 'EDGE_ENHANCE_MORE',
                    'EMBOSS', 'FIND_EDGES', 'SHARPEN', 'SMOOTH', 'SMOOTH_MORE'},
    'ImageChops': {'add', 'subtract', 'multiply', 'screen', 'lighter', 'darker', 'difference', 'invert', 'offset',
                   'overlay', 'soft_light', 'hard_light', 'add_modulo', 'subtract_modulo', 'blend', 'composite',
                   'constant', 'duplicate', 'logical_and', 'logical_or', 'logical_xor'},
    'ImageOps': {'autocontrast', 'colorize', 'scale', 'expand', 'fit', 'flip', 'mirror', 'grayscale', 'invert',
                 'posterize', 'solarize', 'equalize', 'crop', 'pad', 'contain', 'cover'},
    'ImageEnhance': {'Color', 'Contrast', 'Brightness', 'Sharpness'},
    'ImageColor': {'getrgb', 'getcolor'},
    'ImageStat': {'Stat'},
}
PILLOW = set(MAY) - {'math', 'glass'}
ROOM = {'read', 'screens'}          # of themes/room.py, for a theme's file that draws by the room (faults, room=True)
# never a name of these, on anything: files, the desktop, fonts read from disk, text evaluated, and a
# stretch the project does not use (tests/test_stretch.py)
# Nor words on the page, a font, the picture's own inner object, a frame of the running program, or a way to
# end a worker from inside a picture. And no attribute at all that begins with an underscore.
NO_ATTRIBUTE = {'open', 'save', 'show', 'truetype', 'load_default', 'load_path', 'eval', 'fromfile', 'tofile',
                'fp', 'filename', 'NEAREST', 'text', 'multiline_text', 'getfont', 'font', 'font_variant', 'im',
                'getim', 'gi_frame', 'gi_code', 'cr_frame', 'ag_frame', 'f_builtins', 'f_globals', 'f_locals',
                'f_back', 'f_code', 'tb_frame', 'throw', 'send'}
NO_NAME = {'open', 'exec', 'eval', 'compile', 'input', 'print', 'globals', 'locals', 'vars', 'getattr', 'setattr',
           'delattr', 'breakpoint', 'exit', 'quit', 'help', 'memoryview', 'type', 'object', 'super', 'dir',
           'hasattr', 'id', 'classmethod', 'staticmethod', 'property', 'callable', 'license', 'credits', 'copyright'}
NO_NODE = tuple(getattr(ast, name) for name in
                ('Global', 'Nonlocal', 'With', 'AsyncWith', 'Try', 'TryStar', 'Raise', 'ClassDef', 'Await', 'Yield',
                 'YieldFrom', 'While', 'AsyncFunctionDef', 'AsyncFor', 'Delete') if hasattr(ast, name))


def faults(source, glass=(1, None), room=False):
    """What in `source` is more than drawing, in words: [] for a file that only draws.
    glass: where the file stands to the glass's boxes, as its one import of this project
    has it: (the dots, the module after them) of `from . import panel as glass`, which is
    (1, None) for a file beside panel.py and (3, 'devices.deck') for a theme's own.
    room: the file is a theme's that draws by the room, and may also take the room's table
    (`from .. import room`, of it ROOM) and names of the theme's own field.py
    (`from .field import ...`, each under its own name)."""
    tree = ast.parse(source)
    found, modules = [], set()
    may = {**MAY, 'room': ROOM} if room else MAY
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        said = f'line {node.lineno}: '
        if node not in tree.body:
            found.append(said + 'an import inside a function')
        names = [(name.name, name.asname) for name in node.names]
        if isinstance(node, ast.Import):
            if names != [('math', None)]:
                found.append(said + f'import of {names}: only `import math`')
            modules.add('math')
        elif room and (node.level, node.module, names) == (2, None, [('room', None)]):
            modules.add('room')
        elif room and (node.level, node.module) == (1, 'field') and all(asname is None and not name.startswith('_')
                                                                         for name, asname in names):
            pass                                # the theme's own field: its mathematics, by the names it gives them
        elif node.level:
            if (node.level, node.module, names) != (*glass, [('panel', 'glass')]):
                found.append(said + f"from this project: only `from {'.' * glass[0]}{glass[1] or ''} import panel as glass`")
            modules.add('glass')
        elif node.module != 'PIL' or any(asname or name not in PILLOW for name, asname in names):
            found.append(said + f'from {node.module} import {names}: only Pillow\'s {sorted(PILLOW)}, under their own names')
        else:
            modules.update(name for name, _ in names)
    as_module = set()                           # the uses of a module's name that are `module.name`
    for node in ast.walk(tree):
        said = f"line {getattr(node, 'lineno', '?')}: "
        if isinstance(node, NO_NODE):
            found.append(said + f'{type(node).__name__.lower()}: a drawing has no need of it')
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith('_') or node.attr in NO_ATTRIBUTE:
                found.append(said + f'.{node.attr}')
            if isinstance(node.value, ast.Name) and node.value.id in modules and isinstance(node.value.ctx, ast.Load):
                as_module.add(id(node.value))
                of = may[node.value.id]
                if of is not None and node.attr not in of:
                    found.append(said + f'{node.value.id}.{node.attr}: of {node.value.id} only {sorted(of)}')
                if not isinstance(node.ctx, ast.Load):
                    found.append(said + f'{node.value.id}.{node.attr} set or deleted: a module is the whole app\'s')
        elif isinstance(node, (ast.FunctionDef, ast.arg)):
            if (node.name if isinstance(node, ast.FunctionDef) else node.arg) in modules:
                found.append(said + 'a name of its own that is a module\'s')
        if isinstance(node, (ast.FunctionDef, ast.Lambda)):
            for default in node.args.defaults + [given for given in node.args.kw_defaults if given is not None]:
                if not isinstance(default, ast.Constant):
                    found.append(said + 'a default that is not a plain value: it would be kept from call to call')
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            if node.id in NO_NAME or node.id.startswith('__'):
                found.append(f'line {node.lineno}: {node.id}')
            elif node.id in modules and id(node) not in as_module:
                found.append(f'line {node.lineno}: {node.id} used as more than `{node.id}.name`')
    return found
