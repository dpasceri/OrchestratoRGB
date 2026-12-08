// Two measures of building a 3D model, for the tests that keep the page quick to load.
//
// counted(): how much a build makes. Every number it puts in a geometry's buffers (kept
// or thrown away while it builds) and every value of the textures it makes are counted.
// A limit on that limits how much the model puts on the page, the same on any PC and
// under any load. It says nothing of how long the build takes: the same numbers can take
// ten times as long to work out.
//
// How long a build takes is measured as this thread's processor time. A clock on the
// wall also counts the time a busy PC gives to other programs (builds of 12 to 500 ms
// measure several times that while the other test files load every core); this
// thread's own time leaves that out. A test's limit is in milliseconds, on the build it
// times: counted() gives the time of its own build (`ms`), the first in its process where
// that is the one a test times; cpuMs() gives the best of a few more, warm, where a test
// takes the best of a few, so that a collection of the heap that fell in one is left out.
//
//   import { counted, cpuMs } from './build_work.mjs';
//   const { value: model, work, ms } = counted(T, () => createCase7000D(T));     // its first build
//   assert.ok(work <= 25_000_000 && ms < 1500);
//   assert.ok(cpuMs(() => createCaseMonitor(T)) < 60);                          // the best of three

export function counted(T, build) {
  let numbers = 0;
  const values = (image) => image?.data?.length ?? (image?.width ?? 0) * (image?.height ?? 0) * 4;
  const buffers = [T.BufferAttribute.prototype, T.InterleavedBuffer.prototype];
  for (const owner of buffers) {
    // Both constructors keep their numbers with `this.array = array`: that first
    // assignment on each new buffer is counted, and the buffer then holds them itself.
    Object.defineProperty(owner, 'array', {
      configurable: true,
      set(array) {
        numbers += array?.length ?? 0;
        Object.defineProperty(this, 'array', { value: array, writable: true, configurable: true, enumerable: true });
      },
    });
  }
  // A texture's pixels live in its Source (`this.data = image`, and `texture.image = ...`
  // after): every picture a source is given while the model builds is counted.
  Object.defineProperty(T.Source.prototype, 'data', {
    configurable: true,
    set(first) {
      let held = first;
      numbers += values(first);
      Object.defineProperty(this, 'data', {
        configurable: true,
        enumerable: true,
        get: () => held,
        set: (image) => {
          numbers += values(image);
          held = image;
        },
      });
    },
  });
  try {
    const before = process.threadCpuUsage();
    const value = build();
    const spent = process.threadCpuUsage(before);
    return { value, work: numbers, ms: (spent.user + spent.system) / 1000 };
  } finally {
    for (const owner of buffers) delete owner.array;
    delete T.Source.prototype.data;
  }
}

export function cpuMs(build, builds = 3) {
  let best = Infinity;
  for (let k = 0; k < builds; k++) {
    const before = process.threadCpuUsage();
    build();
    const spent = process.threadCpuUsage(before);
    best = Math.min(best, (spent.user + spent.system) / 1000);
  }
  return best;
}
