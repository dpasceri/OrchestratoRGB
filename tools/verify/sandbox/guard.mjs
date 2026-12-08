// The sandbox's guard for every node a test starts (tools/verify/sandbox).
//
// Loaded before anything else by NODE_OPTIONS=--import (sandbox.Run makes that
// environment), and it does nothing unless RGB_SANDBOX is 1. It stops, at once and
// with a plain message, what would touch the real PC: starting a program the
// sandbox names (PROGRAMS in tools/verify/sandbox/__init__.py), connecting or
// sending to a live service's port or off this machine, and signalling a process
// this one did not start. Each stop is also written to the test's log, so a test
// that catches the error still fails in check.py; so is a test file that ends its own
// process, which would lose what node:test had not yet said. Files are not watched
// here, so node reads the sandbox's own files (this one, report.mjs) wherever they lie,
// in the owner's home too. What keeps node's files in bounds is the test's PC of its
// own (private.py): no device and none of the owner's private folders are there to
// open, and the owner's home, the checkout and the sandbox's own folder are read-only;
// the rest of the home can be read. Where this machine allows no such PC (check.py says
// how much it allows), what node opens is not watched: it can read and write the
// owner's home and the checkout.
import childProcess from 'node:child_process';
import dgram from 'node:dgram';
import { appendFileSync } from 'node:fs';
import { syncBuiltinESMExports } from 'node:module';
import net from 'node:net';
import { basename, resolve } from 'node:path';

const env = process.env;

function list(name, fallback) {
  try {
    return JSON.parse(env[name] || 'null') ?? fallback;
  } catch {
    return fallback;
  }
}

export class SandboxError extends Error {
  constructor(message) {
    super(message);
    this.name = 'SandboxError';
    this.code = 'ERR_SANDBOX';
  }
}

if (env.RGB_SANDBOX === '1' && !globalThis.__rgbSandbox) {
  globalThis.__rgbSandbox = true;
  const PROGRAMS = list('RGB_SANDBOX_PROGRAMS', {});
  const PORTS = list('RGB_SANDBOX_PORTS', {});
  const OWN = list('RGB_SANDBOX_OWN', []).map((p) => p.replace(/\/+$/, '') + '/');
  const OWN_NET = env.RGB_SANDBOX_NET === 'own';
  const LOG = env.RGB_SANDBOX_LOG;
  const SHELLS = new Set(['sh', 'bash', 'dash', 'zsh', 'ksh', 'fish']);
  const WRAPPERS = new Set(['env', 'nohup', 'setsid', 'timeout', 'nice', 'ionice', 'stdbuf', 'xargs', 'flock',
    'chrt', 'taskset', 'script', 'strace', 'ltrace', 'time', 'exec', 'command', 'unshare']);
  const started = new Set();          // the processes this one started: the only ones it may signal

  const where = () => {
    const test = env.NODE_TEST_CONTEXT ? 'a test' : 'a script';
    return `${env.RGB_SANDBOX_NAME || test} (node)`;
  };
  const stop = (kind, problem) => {
    const who = where();
    if (LOG) {
      try {
        appendFileSync(LOG, [kind, problem, who].map((s) => String(s).replace(/[\t\n]/g, ' ')).join('\t') + '\n');
      } catch {}
    }
    throw new SandboxError(`sandbox: ${who} tried to ${problem}. A test may not touch the real PC: it uses a fake, `
      + 'its own temporary folder or a server of its own on port 0 (tools/verify/sandbox).');
  };

  const word = (w) => String(w ?? '');
  function programProblem(file, args = [], depth = 0) {
    const name = basename(word(file));
    if (Object.hasOwn(PROGRAMS, name)) return `start ${name} (\`${[file, ...args].map(word).join(' ').slice(0, 200)}\`): ${PROGRAMS[name]}`;
    if (SHELLS.has(name)) {
      const k = args.indexOf('-c');
      if (k >= 0 && k + 1 < args.length) return shellProblem(word(args[k + 1]));
    }
    if (WRAPPERS.has(name) && depth < 4) {
      for (let k = 0; k < args.length; k++) {
        const base = basename(word(args[k]));
        if (Object.hasOwn(PROGRAMS, base) || SHELLS.has(base)) {
          const found = programProblem(args[k], args.slice(k + 1), depth + 1);
          if (found) return found;
        }
      }
    }
    if (/^(python|node)/.test(name)) {
      for (const a of args.map(word)) {
        if (['-c', '-m', '-e', '--eval', '-p', '--print', '--input-type=module'].includes(a)) break;
        if (!a.startsWith('-')) {
          if (Object.hasOwn(PROGRAMS, basename(a))) return programProblem(a, [], depth + 1);
          break;
        }
      }
    }
    return null;
  }
  function shellProblem(command) {
    for (const part of word(command).split(/[\s;|&()`$'"]+/)) {
      const base = basename(part);
      if (part && Object.hasOwn(PROGRAMS, base)) return `start ${base} (\`${command.slice(0, 200)}\`): ${PROGRAMS[base]}`;
    }
    return null;
  }

  const wrap = (name, judge) => {
    const real = childProcess[name];
    childProcess[name] = function guarded(...args) {
      const problem = judge(...args);
      if (problem) stop('program', problem);
      const child = real.apply(this, args);
      if (child && typeof child.pid === 'number') started.add(child.pid);
      return child;
    };
  };
  const fileArgs = (file, args) => programProblem(file, Array.isArray(args) ? args : []);
  const shellArgs = (command) => shellProblem(command);
  const withShell = (file, args, options) => {
    const opts = Array.isArray(args) ? options : args;
    if (opts && opts.shell) return shellProblem([file, ...(Array.isArray(args) ? args : [])].map(word).join(' '));
    return fileArgs(file, args);
  };
  wrap('spawn', withShell);
  wrap('spawnSync', withShell);
  wrap('execFile', withShell);
  wrap('execFileSync', withShell);
  wrap('exec', shellArgs);
  wrap('execSync', shellArgs);
  wrap('fork', (modulePath, args) => programProblem(process.execPath, [word(modulePath), ...(Array.isArray(args) ? args : [])]));

  const loopback = (host) => {
    const h = String(host ?? 'localhost').toLowerCase().replace(/^\[|\]$/g, '');
    return h === '' || h === 'localhost' || h === 'ip6-localhost' || h === '::1' || h === '0.0.0.0' || h === '::'
      || h.startsWith('127.') || h.startsWith('::ffff:127.');
  };
  function addressProblem(verb, port, host, path) {
    if (path !== undefined && path !== null) {
      const p = String(path);
      if (p.startsWith('\0')) return OWN_NET ? null : `${verb} the abstract socket ${JSON.stringify(p.slice(1))}, which the desktop may own`;
      if (p === '/run/rgb-numpad.sock') return `${verb} ${p}, the number pad's typist (it types into the owner's desktop)`;
      if (OWN.some((own) => (p + '/').startsWith(own))) return null;
      return `${verb} the socket ${p}, outside the test's own folders`;
    }
    if (port === undefined || port === null) return null;
    if (loopback(host)) {
      const name = PORTS[String(Number(port))];
      return name ? `${verb} ${host ?? 'localhost'}:${port}, ${name}` : null;
    }
    return `${verb} ${host}:${port}, off this machine`;
  }

  const connect = net.Socket.prototype.connect;
  net.Socket.prototype.connect = function guardedConnect(...args) {
    let a = args;
    if (Array.isArray(a[0])) a = a[0];         // net.connect() hands its own sorted arguments on
    const first = a[0];
    let problem = null;
    if (first && typeof first === 'object') problem = addressProblem('connect to', first.port, first.host, first.path);
    else if (typeof first === 'string' && !/^\d+$/.test(first)) problem = addressProblem('connect to', undefined, undefined, first);
    else problem = addressProblem('connect to', first, typeof a[1] === 'string' ? a[1] : undefined);
    if (problem) stop('network', problem);
    return connect.apply(this, args);
  };

  const send = dgram.Socket.prototype.send;
  dgram.Socket.prototype.send = function guardedSend(msg, ...rest) {
    // send(msg[, offset, length], port[, address][, callback])
    const values = rest.filter((v) => typeof v !== 'function');
    let port, address;
    if (values.length >= 3 && typeof values[0] === 'number' && typeof values[1] === 'number') [, , port, address] = values;
    else [port, address] = values;
    if (port !== undefined) {
      const problem = addressProblem('send to', port, address ?? 'localhost');
      if (problem) stop('network', problem);
    }
    return send.call(this, msg, ...rest);
  };
  const dconnect = dgram.Socket.prototype.connect;
  dgram.Socket.prototype.connect = function guardedDgramConnect(port, address, ...rest) {
    const problem = addressProblem('connect to', port, typeof address === 'string' ? address : 'localhost');
    if (problem) stop('network', problem);
    return dconnect.call(this, port, address, ...rest);
  };

  const kill = process.kill.bind(process);
  process.kill = function guardedKill(pid, signal) {
    if (signal !== 0 && pid !== process.pid && !started.has(pid)) {
      stop('signal', `signal the process ${pid}, which this test did not start`);
    }
    return kill(pid, signal);
  };

  // In the test file's own process an exit ends node:test before it has said what already
  // failed, and node --test then counts the whole file as one passing test
  // (`after(() => process.exit(0))` after a failing test passes). process.exit()
  // ends through process.reallyExit, so each such end is written to the log, and check.py
  // fails the file. Only in that process: a node the test starts may end as it likes.
  const file = env.RGB_SANDBOX_TREE && env.RGB_SANDBOX_NAME ? resolve(env.RGB_SANDBOX_TREE, env.RGB_SANDBOX_NAME) : null;
  if (env.NODE_TEST_CONTEXT && file && process.argv[1] && resolve(process.argv[1]) === file) {
    const reallyExit = process.reallyExit;
    process.reallyExit = function guardedExit(code) {
      if (LOG) {
        try {
          appendFileSync(LOG, `exit\tit ended its own process (exit code ${code ?? 0}) before node:test had said how its tests went\t${where()}\n`);
        } catch {}
      }
      return reallyExit.call(process, code);
    };
  }

  syncBuiltinESMExports();
}
