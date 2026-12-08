"""The graphics card's numbers, read with what this PC already has: AMD's own library (ADL
and ADLX, which the card's driver brings) and Windows itself (its graphics kernel and its
performance counters). It only reads.

    .venv\\Scripts\\python.exe tools\\windows\\card_numbers.py                       (who the card is, and one reading each way)
    .venv\\Scripts\\python.exe tools\\windows\\card_numbers.py --watch 600 --csv FILE  (a reading a second, with what each cost)
    .venv\\Scripts\\python.exe tools\\windows\\card_numbers.py --names i2c led         (names AMD's library offers: read from
                                                                                    the file, none of them called)

Nothing is installed, no driver is loaded and no administrator rights are asked for. No
function with "Set" in its name is called, nothing is asked of the card's I2C lines and
nothing of its lights. Of ADLX only the services that hand a number back are used: ADLX is
reached through tables of functions, where a wrong place would call something else, so
every place used is named below, taken from the headers AMD publishes with its SDK
(GPUOpen-LibrariesAndSDKs/ADLX: ISystem.h, IPerformanceMonitoring.h). ADL's sensor numbers
are from adl_defines.h of AMD's display-library, Windows' from Microsoft's d3dkmthk.h.
"""
import argparse
import csv
import ctypes
from ctypes import wintypes as wt
import statistics
import struct
import sys
import time
import winreg

ADL_DLL = r'C:\Windows\System32\atiadlxx.dll'
ADLX_DLL = r'C:\Windows\System32\amdadlx64.dll'

# ADL's sensors (ADL_PMLOG_SENSORS in adl_defines.h), with the unit as readings on a real card bear it out.
SENSORS = {
    1: 'clock MHz', 2: 'memory clock MHz', 3: 'SoC clock MHz', 4: 'UVD clock 1', 5: 'UVD clock 2', 6: 'VCE clock',
    7: 'VCN clock', 8: 'temperature C', 9: 'memory temperature C', 10: 'VR VDDC temperature C',
    11: 'VR MVDD temperature C', 12: 'liquid temperature C', 13: 'PLX temperature C', 14: 'fan rpm', 15: 'fan %',
    16: 'SoC voltage mV', 17: 'SoC power W', 18: 'SoC current A', 19: 'load %', 20: 'memory load %',
    21: 'voltage mV', 22: 'memory voltage mV', 23: 'chip power W', 24: 'VR SoC temperature C',
    25: 'VR MVDD0 temperature C', 26: 'VR MVDD1 temperature C', 27: 'hot spot C', 28: 'GFX temperature C',
    29: 'SoC temperature C', 30: 'GFX power W', 31: 'GFX current A', 32: 'CPU temperature C', 33: 'CPU power W',
    34: 'CPU clock MHz', 35: 'throttler status', 36: 'VCN1 clock 1', 37: 'VCN1 clock 2', 38: 'SmartShift CPU',
    39: 'SmartShift dGPU', 40: 'bus speed', 41: 'bus lanes', 42: 'liquid 0 temperature C',
    43: 'liquid 1 temperature C', 44: 'F clock MHz', 45: 'CPU throttler status', 46: 'paired chip power',
    47: 'total power limit', 48: 'APU power limit', 49: 'dGPU power limit', 50: 'hot spot GCD C',
    51: 'hot spot MCD C', 52: 'throttled by temperature %', 53: 'throttled by memory temperature %',
    54: 'throttled by VR temperature %', 55: 'throttled by power %', 56: 'throttled by current %',
    57: 'throttled by voltage %', 58: 'bus highest speed', 71: 'NPU clock', 72: 'NPU busy', 73: 'board power W',
    74: 'intake temperature C',
}


def thread_cycles(kernel32=ctypes.WinDLL('kernel32')):
    cycles = ctypes.c_uint64()
    kernel32.QueryThreadCycleTime(wt.HANDLE(kernel32.GetCurrentThread()), ctypes.byref(cycles))
    return cycles.value


def process_cycles(kernel32=ctypes.WinDLL('kernel32')):
    """Every thread of this program together, those a library started too."""
    cycles = ctypes.c_uint64()
    kernel32.QueryProcessCycleTime(wt.HANDLE(kernel32.GetCurrentProcess()), ctypes.byref(cycles))
    return cycles.value


def megahertz():
    """The processor's own rate, which is what Windows counts a thread's cycles in."""
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as key:
        return winreg.QueryValueEx(key, '~MHz')[0]


def cost(read, rate=megahertz()):
    """(what it read, the time it took in ms, this thread's processor time for it in ms)"""
    cycles, began = thread_cycles(), time.perf_counter()
    got = read()
    return got, (time.perf_counter() - began) * 1000, (thread_cycles() - cycles) / (rate * 1000)


class AdapterInfo(ctypes.Structure):
    _fields_ = [('size', ctypes.c_int), ('index', ctypes.c_int), ('udid', ctypes.c_char * 256),
                ('bus', ctypes.c_int), ('device', ctypes.c_int), ('function', ctypes.c_int), ('vendor', ctypes.c_int),
                ('name', ctypes.c_char * 256), ('display', ctypes.c_char * 256), ('present', ctypes.c_int),
                ('exist', ctypes.c_int), ('driver', ctypes.c_char * 256), ('driver_more', ctypes.c_char * 256),
                ('pnp', ctypes.c_char * 256), ('os_display', ctypes.c_int)]


class Sensor(ctypes.Structure):
    _fields_ = [('supported', ctypes.c_int), ('value', ctypes.c_int)]


class Sensors(ctypes.Structure):
    _fields_ = [('size', ctypes.c_int), ('sensors', Sensor * 256)]


class Versions(ctypes.Structure):
    _fields_ = [('driver', ctypes.c_char * 256), ('catalyst', ctypes.c_char * 256), ('crimson', ctypes.c_char * 256),
                ('link', ctypes.c_char * 256)]


class Adl:
    """AMD's older library, plain functions. Used here: Main_Control_Create and Destroy, and names ending in Get."""

    def __init__(self):
        self.dll = ctypes.WinDLL(ADL_DLL)
        self.kept = []
        self.alloc = ctypes.WINFUNCTYPE(ctypes.c_void_p, ctypes.c_int)(self.give)
        self.context = ctypes.c_void_p()
        self.ask('ADL2_Main_Control_Create', self.alloc, 1, ctypes.byref(self.context), context=False)
        self.index = self.pick()

    def give(self, size):
        self.kept.append(ctypes.create_string_buffer(size))
        return ctypes.addressof(self.kept[-1])

    def ask(self, name, *args, context=True, may=(0, 1)):
        answer = getattr(self.dll, name)(*((self.context,) if context else ()), *args)
        if answer not in may:
            raise OSError(f'{name} said {answer}')
        return answer

    def adapters(self):
        count = ctypes.c_int()
        self.ask('ADL2_Adapter_NumberOfAdapters_Get', ctypes.byref(count))
        infos = (AdapterInfo * count.value)()
        self.ask('ADL2_Adapter_AdapterInfo_Get', infos, ctypes.sizeof(infos))
        return list(infos)

    def pick(self):
        """The first of ADL's adapters that answers for its sensors (ADL lists one for each of a card's outputs)."""
        for info in self.adapters():
            if info.present and b'VEN_1002' in info.udid:
                try:
                    self.sensors(info.index)
                    return info.index
                except OSError:
                    pass
        raise OSError('no AMD card answers for its sensors')

    def sensors(self, index=None):
        out = Sensors()
        self.ask('ADL2_New_QueryPMLogData_Get', self.index if index is None else index, ctypes.byref(out), may=(0,))
        return {place: out.sensors[place].value for place in range(256) if out.sensors[place].supported}

    def memory(self):
        """(what VRAMUsage_Get says, dedicated megabytes in use, shared). The first is more than the card has (22,778
        on a card of 16,304), so it is not the memory in use; the second agrees with ADLX and Windows to the megabyte."""
        found = []
        for name in ('ADL2_Adapter_VRAMUsage_Get', 'ADL2_Adapter_DedicatedVRAMUsage_Get', 'ADL2_Adapter_SharedVRAMUsage_Get'):
            megabytes = ctypes.c_int()
            try:
                self.ask(name, self.index, ctypes.byref(megabytes), may=(0,))
                found.append(megabytes.value)
            except OSError:
                found.append(None)
        return found

    def versions(self):
        versions = Versions()
        self.ask('ADL2_Graphics_VersionsX2_Get', ctypes.byref(versions))
        return versions.driver.decode(), versions.catalyst.decode(), versions.crimson.decode()

    def read(self):
        sensors = self.sensors()
        got = {SENSORS.get(place, f'sensor {place}'): value for place, value in sensors.items()}
        got['what VRAMUsage_Get says MB'], got['memory in use MB'], got['shared MB'] = self.memory()
        return got

    def close(self):
        self.ask('ADL2_Main_Control_Destroy')


# ADLX: the place of each function in its table, from the "Vtbl" structs of AMD's headers.
SYSTEM_GET_GPUS, SYSTEM_GET_PERFORMANCE = 1, 9                      # IADLXSystemVtbl (it has no Acquire or Release)
RELEASE, QUERY_INTERFACE = 1, 2                                     # every other interface: Acquire 0, then these
LIST_SIZE, LIST_AT_GPU = 3, 11                                      # IADLXGPUListVtbl
GPU = {'vendor': 3, 'name': 7, 'pnp': 9, 'memory kind': 12, 'device': 14, 'revision': 15, 'subsystem': 16,
       'subsystem vendor': 17}                                      # IADLXGPUVtbl, each a (const char**)
GPU_TOTAL_VRAM, GPU_BIOS = 11, 13
PERFORMANCE_GET_INTERVAL, PERFORMANCE_NOW, PERFORMANCE_SUPPORT = 5, 18, 21   # IADLXPerformanceMonitoringServicesVtbl
SUPPORT = {'load': 3, 'clock': 4, 'memory clock': 5, 'temperature': 6, 'hot spot': 7, 'chip power': 8,
           'board power': 9, 'fan': 10, 'memory in use': 11, 'voltage': 12, 'intake temperature': 24}
METRICS = {'load %': (4, ctypes.c_double), 'clock MHz': (5, ctypes.c_int), 'memory clock MHz': (6, ctypes.c_int),
           'temperature C': (7, ctypes.c_double), 'hot spot C': (8, ctypes.c_double),
           'chip power W': (9, ctypes.c_double), 'board power W': (10, ctypes.c_double), 'fan rpm': (11, ctypes.c_int),
           'memory in use MB': (12, ctypes.c_int), 'voltage mV': (13, ctypes.c_int),
           'intake temperature C': (14, ctypes.c_double)}            # IADLXGPUMetricsVtbl


def method(thing, place, *kinds, result=ctypes.c_int):
    table = ctypes.cast(ctypes.c_void_p(thing), ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    return ctypes.WINFUNCTYPE(result, ctypes.c_void_p, *kinds)(table[place])


class Adlx:
    """AMD's newer library. Every call here hands something back; none changes a setting."""

    def __init__(self):
        self.dll = ctypes.WinDLL(ADLX_DLL)
        full, words = ctypes.c_uint64(), ctypes.c_char_p()
        self.dll.ADLXQueryFullVersion(ctypes.byref(full))
        self.dll.ADLXQueryVersion(ctypes.byref(words))
        self.version = (words.value or b'').decode()
        self.system = ctypes.c_void_p()
        self.dll.ADLXInitialize.argtypes = [ctypes.c_uint64, ctypes.POINTER(ctypes.c_void_p)]
        answer = self.dll.ADLXInitialize(full.value, ctypes.byref(self.system))
        if answer or not self.system.value:
            raise OSError(f'ADLXInitialize said {answer}')
        gpus = self.out('IADLXGPUList', self.system.value, SYSTEM_GET_GPUS)
        if not method(gpus, LIST_SIZE, result=ctypes.c_uint)(gpus):
            raise OSError('ADLX lists no card')
        self.gpu = self.out('IADLXGPU', gpus, LIST_AT_GPU, 0, before=(ctypes.c_uint,))
        method(gpus, RELEASE)(gpus)
        self.performance = self.out('IADLXPerformanceMonitoringServices', self.system.value, SYSTEM_GET_PERFORMANCE)

    def out(self, kind, thing, place, *args, before=()):
        """Call a function whose last argument is where it puts an interface, and give that interface: but only
        once it has said itself that it is of the kind expected, so that no place is ever called in a wrong table."""
        got, same = ctypes.c_void_p(), ctypes.c_void_p()
        answer = method(thing, place, *before, ctypes.POINTER(ctypes.c_void_p))(thing, *args, ctypes.byref(got))
        if answer or not got.value:
            raise OSError(f'ADLX, place {place}, said {answer}')
        asked = method(got.value, QUERY_INTERFACE, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_void_p))
        if asked(got.value, kind, ctypes.byref(same)) or not same.value:
            raise OSError(f'ADLX, place {place}, gave something that is not an {kind}; nothing more is asked of it')
        method(same.value, RELEASE)(same.value)
        return got.value

    def value(self, thing, place, kind):
        got = kind()
        return None if method(thing, place, ctypes.POINTER(kind))(thing, ctypes.byref(got)) else got.value

    def card(self):
        words = {name: self.value(self.gpu, place, ctypes.c_char_p) for name, place in GPU.items()}
        card = {name: (word or b'').decode() for name, word in words.items()}
        card['memory MB'] = self.value(self.gpu, GPU_TOTAL_VRAM, ctypes.c_uint)
        part, version, date = ctypes.c_char_p(), ctypes.c_char_p(), ctypes.c_char_p()
        kinds = [ctypes.POINTER(ctypes.c_char_p)] * 3
        if not method(self.gpu, GPU_BIOS, *kinds)(self.gpu, ctypes.byref(part), ctypes.byref(version), ctypes.byref(date)):
            card['its own program'] = ', '.join((word.value or b'').decode() for word in (part, version, date))
        return card

    def offered(self):
        """Which numbers ADLX says this card gives, and how often ADLX samples them (ms)."""
        support = self.out('IADLXGPUMetricsSupport', self.performance, PERFORMANCE_SUPPORT, self.gpu, before=(ctypes.c_void_p,))
        said = {name: bool(self.value(support, place, ctypes.c_uint8)) for name, place in SUPPORT.items()}
        method(support, RELEASE)(support)
        return said, self.value(self.performance, PERFORMANCE_GET_INTERVAL, ctypes.c_int)

    def read(self):
        metrics = self.out('IADLXGPUMetrics', self.performance, PERFORMANCE_NOW, self.gpu, before=(ctypes.c_void_p,))
        got = {name: self.value(metrics, place, kind) for name, (place, kind) in METRICS.items()}
        method(metrics, RELEASE)(metrics)
        return got

    def close(self):
        method(self.performance, RELEASE)(self.performance)
        method(self.gpu, RELEASE)(self.gpu)
        self.dll.ADLXTerminate()


class KmtAdapter(ctypes.Structure):
    _fields_ = [('handle', ctypes.c_uint32), ('luid_low', ctypes.c_uint32), ('luid_high', ctypes.c_int32),
                ('sources', ctypes.c_uint32), ('precise', ctypes.c_int32)]


class KmtList(ctypes.Structure):
    _fields_ = [('count', ctypes.c_uint32), ('adapters', ctypes.POINTER(KmtAdapter))]


class KmtQuery(ctypes.Structure):
    _fields_ = [('handle', ctypes.c_uint32), ('kind', ctypes.c_uint32), ('data', ctypes.c_void_p),
                ('size', ctypes.c_uint32)]


class KmtIds(ctypes.Structure):
    _fields_ = [('adapter', ctypes.c_uint32), ('vendor', ctypes.c_uint32), ('device', ctypes.c_uint32),
                ('subvendor', ctypes.c_uint32), ('subsystem', ctypes.c_uint32), ('revision', ctypes.c_uint32),
                ('bus', ctypes.c_uint32)]


class KmtNow(ctypes.Structure):
    _fields_ = [('adapter', ctypes.c_uint32), ('memory_clock', ctypes.c_uint64), ('memory_clock_most', ctypes.c_uint64),
                ('memory_clock_most_oc', ctypes.c_uint64), ('memory_moved', ctypes.c_uint64),
                ('pcie_moved', ctypes.c_uint64), ('fan', ctypes.c_uint32), ('power', ctypes.c_uint32),
                ('temperature', ctypes.c_uint32), ('powered', ctypes.c_ubyte)]


class KmtNode(ctypes.Structure):
    _fields_ = [('node', ctypes.c_uint32), ('adapter', ctypes.c_uint32), ('clock', ctypes.c_uint64),
                ('clock_most', ctypes.c_uint64), ('clock_most_oc', ctypes.c_uint64), ('voltage', ctypes.c_uint32),
                ('voltage_most', ctypes.c_uint32), ('voltage_most_oc', ctypes.c_uint32), ('latency', ctypes.c_uint64)]


class Kmt:
    """Windows' graphics kernel, asked as Task Manager asks it (D3DKMTQueryAdapterInfo: a question, never a setting)."""
    DEVICE_IDS, NODE_NOW, ADAPTER_NOW = 31, 61, 62      # KMTQAITYPE_PHYSICALADAPTERDEVICEIDS, _NODEPERFDATA, _ADAPTERPERFDATA

    def __init__(self, vendor=0x1002):
        self.gdi32 = ctypes.WinDLL('gdi32')
        listed = KmtList()
        self.gdi32.D3DKMTEnumAdapters2(ctypes.byref(listed))
        adapters = (KmtAdapter * listed.count)()
        listed.adapters = adapters
        if self.gdi32.D3DKMTEnumAdapters2(ctypes.byref(listed)):
            raise OSError('Windows would not list its graphics adapters')
        self.handle = self.luid = self.ids = None
        for adapter in adapters[:listed.count]:
            ids = KmtIds()
            if self.handle is None and not self.query(adapter.handle, self.DEVICE_IDS, ids) and ids.vendor == vendor:
                self.handle, self.ids = adapter.handle, ids
                self.luid = f'luid_0x{adapter.luid_high & 0xFFFFFFFF:08X}_0x{adapter.luid_low:08X}'
            else:
                self.shut(adapter.handle)
        if self.handle is None:
            raise OSError('Windows lists no AMD card')

    def query(self, handle, kind, data):
        return self.gdi32.D3DKMTQueryAdapterInfo(ctypes.byref(KmtQuery(handle, kind, ctypes.addressof(data), ctypes.sizeof(data))))

    def shut(self, handle):
        self.gdi32.D3DKMTCloseAdapter(ctypes.byref(ctypes.c_uint32(handle)))

    def read(self):
        now, node = KmtNow(), KmtNode()
        if self.query(self.handle, self.ADAPTER_NOW, now):
            raise OSError('Windows would not give the adapter its numbers')
        got = {'temperature C': now.temperature / 10, 'fan rpm': now.fan, 'power % of its most': now.power / 10,
               'memory clock MHz': now.memory_clock / 1e6, 'powered': now.powered}
        if not self.query(self.handle, self.NODE_NOW, node):
            got['clock MHz'], got['voltage mV'] = node.clock / 1e6, node.voltage
        return got

    def close(self):
        self.shut(self.handle)


class Pdh:
    """Windows' performance counters for the card: load by kind of work, and memory in use."""
    PATHS = {'load': r'\GPU Engine(*)\Utilization Percentage', 'dedicated': r'\GPU Adapter Memory(*)\Dedicated Usage',
             'shared': r'\GPU Adapter Memory(*)\Shared Usage'}
    MORE = 0x800007D2

    def __init__(self, luid):
        self.pdh, self.luid = ctypes.WinDLL('pdh'), luid.lower()
        self.query = wt.HANDLE()
        if self.pdh.PdhOpenQueryW(None, 0, ctypes.byref(self.query)):
            raise OSError('Windows would not open its counters')
        self.counters = {}
        for name, path in self.PATHS.items():
            counter = wt.HANDLE()
            if self.pdh.PdhAddEnglishCounterW(self.query, path, 0, ctypes.byref(counter)):
                raise OSError(f'Windows has no counter {path}')
            self.counters[name] = counter
        self.pdh.PdhCollectQueryData(self.query)

    def values(self, counter):
        """{instance: value} of one counter with a star in it."""
        size, count = wt.DWORD(0), wt.DWORD(0)
        if self.pdh.PdhGetFormattedCounterArrayW(counter, 0x200, ctypes.byref(size), ctypes.byref(count), None) & 0xFFFFFFFF != self.MORE:
            return {}
        raw = ctypes.create_string_buffer(size.value)
        if self.pdh.PdhGetFormattedCounterArrayW(counter, 0x200, ctypes.byref(size), ctypes.byref(count), raw):
            return {}
        found = {}
        for index in range(count.value):
            name, status, value = struct.unpack_from('<QI4xd', raw, 24 * index)
            if status in (0, 1):
                found[ctypes.wstring_at(name).lower()] = value
        return found

    def read(self):
        self.pdh.PdhCollectQueryData(self.query)
        kinds = {}
        for instance, value in self.values(self.counters['load']).items():
            if self.luid in instance:
                kind = instance.rsplit('engtype_', 1)[-1]
                kinds[kind] = kinds.get(kind, 0.0) + value
        got = {'load % (the busiest kind of work)': max(kinds.values(), default=None), 'load % (3D)': kinds.get('3d')}
        for name in ('dedicated', 'shared'):
            mine = [value for instance, value in self.values(self.counters[name]).items() if self.luid in instance]
            got[f'{name} MB'] = sum(mine) / 2 ** 20 if mine else None
        return got

    def close(self):
        self.pdh.PdhCloseQuery(self.query)


def names(path, words):
    """The names a DLL offers that have one of the words in them, read from the file. Nothing is loaded or called."""
    data = open(path, 'rb').read()
    pe = struct.unpack_from('<I', data, 0x3C)[0]
    sections, optional_size = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
    optional = pe + 24
    table_rva = struct.unpack_from('<I', data, optional + (112 if struct.unpack_from('<H', data, optional)[0] == 0x20B else 96))[0]
    spans = [struct.unpack_from('<IIII', data, optional + optional_size + 40 * index + 8) for index in range(sections)]

    def at(rva):
        for size, address, raw_size, raw_at in spans:
            if address <= rva < address + max(size, raw_size):
                return rva - address + raw_at
        raise ValueError(rva)

    table = at(table_rva)
    count, names_rva = struct.unpack_from('<I', data, table + 24)[0], struct.unpack_from('<I', data, table + 32)[0]
    found = []
    for index in range(count):
        start = at(struct.unpack_from('<I', data, at(names_rva) + 4 * index)[0])
        found.append(data[start:data.index(b'\0', start)].decode('ascii', 'replace'))
    return [name for name in found if not words or any(word.lower() in name.lower() for word in words)]


def sources():
    """[(name, the open source)] of every way that opens on this PC, and what the others said."""
    kmt = None
    opened, failed = [], []
    for name, make in (('adl', Adl), ('adlx', Adlx), ('windows', Kmt), ('counters', None)):
        try:
            if name == 'counters':
                source = Pdh(kmt.luid)
            else:
                source = make()
                kmt = source if name == 'windows' else kmt
            opened.append((name, source))
        except Exception as error:
            failed.append((name, repr(error)))
    return opened, failed


def shown(value):
    return '' if value is None else f'{value:.1f}' if isinstance(value, float) else str(value)


def once(opened, failed):
    for name, source in opened:
        if name == 'adl':
            print('ADL (atiadlxx.dll): driver', ', '.join(word for word in source.versions() if word))
            for info in source.adapters():
                if info.present:
                    print(f'   adapter {info.index}: {info.name.decode()}, bus {info.bus}, {info.udid.decode().split("&REV")[0]}')
        if name == 'adlx':
            print(f'ADLX (amdadlx64.dll) {source.version}:')
            for word, value in source.card().items():
                print(f'   {word}: {value}')
            said, interval = source.offered()
            print('   it says the card gives:', ', '.join(word for word, yes in said.items() if yes) or 'nothing')
            print('   it says the card does not give:', ', '.join(word for word, yes in said.items() if not yes) or 'nothing')
            print(f'   ADLX samples every {interval} ms')
        if name == 'windows':
            ids = source.ids
            print(f'Windows: PCI {ids.vendor:04x}:{ids.device:04x}, subsystem {ids.subvendor:04x}:{ids.subsystem:04x}, '
                  f'revision {ids.revision:02x}; its counters call it {source.luid}')
    for name, error in failed:
        print(f'{name}: did not open: {error}')
    print()
    for name, source in opened:
        source.read()                                               # the first asking of a way sets it up; the second is timed
        got, took, worked = cost(source.read)
        print(f'{name}: one reading took {took:.2f} ms, {worked:.2f} ms of it processor time')
        for word, value in got.items():
            print(f'   {word}: {shown(value)}')


def watch(opened, seconds, path):
    began_at, worked_at = time.perf_counter(), process_cycles()
    costs = {name: ([], []) for name, _ in opened}
    with open(path, 'w', newline='', encoding='utf-8') as file:
        writer, header = csv.writer(file), None
        for tick in range(seconds):
            wait = began_at + tick - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
            row, columns = [time.strftime('%Y-%m-%d %H:%M:%S')], ['time']
            for name, source in opened:
                try:
                    got, took, worked = cost(source.read)
                except Exception as error:
                    got, took, worked = {'failed': repr(error)}, 0.0, 0.0
                costs[name][0].append(took)
                costs[name][1].append(worked)
                columns += [f'{name}: {word}' for word in got] + [f'{name}: took ms', f'{name}: processor ms']
                row += [shown(value) for value in got.values()] + [f'{took:.3f}', f'{worked:.3f}']
            if header is None:
                header = columns
                writer.writerow(header)
            writer.writerow(row if columns == header else row[:1] + ['the columns changed'] + row[1:])
            file.flush()
    # Counted in the processor's cycles: Windows' own tally of a program's time is taken at its clock's ticks, and
    # misses most of a program that works for a millisecond a second (it said 125 ms where the cycles say 2 s).
    lasted, worked = time.perf_counter() - began_at, (process_cycles() - worked_at) / (megahertz() * 1e6)
    print(f'{seconds} readings in {lasted:.0f} s, written to {path}')
    for name, (took, cycles) in costs.items():
        print(f'   {name}: a reading took {statistics.median(took):.2f} ms in the middle and {max(took):.2f} at the most; '
              f'processor time {statistics.median(cycles):.2f} ms in the middle, {max(cycles):.2f} at the most, '
              f'{sum(cycles):.0f} ms in all')
    print(f'   the whole program: {worked * 1000:.0f} ms of processor time, which is {100 * worked / lasted:.2f} % of one core')


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--watch', type=int, metavar='SECONDS', help='a reading a second for this long')
    parser.add_argument('--csv', help='where --watch writes its readings')
    parser.add_argument('--names', nargs='*', metavar='WORD', help="names AMD's ADL offers with one of these words in them")
    args = parser.parse_args()
    if args.names is not None:
        for path in (ADL_DLL, ADLX_DLL):
            found = names(path, args.names)
            print(f'{path}: {len(found)} names' + (f' with {" or ".join(args.names)} in them' if args.names else ''))
            for name in found:
                print('  ', name)
        return 0
    opened, failed = sources()
    try:
        if args.watch:
            if not args.csv:
                parser.error('--watch needs --csv FILE')
            for name, error in failed:
                print(f'{name}: did not open: {error}')
            watch(opened, args.watch, args.csv)
        else:
            once(opened, failed)
    finally:
        for _, source in opened:
            source.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
