// A node:test reporter for check.py: one JSON line for each test that ends, with
// its name, how long it took, why it was skipped or is still to do, and, when it
// failed, the first lines of what it threw.
//
//   node --test --test-reporter=./report.mjs --test-reporter-destination=out.jsonl a.mjs

function describe(error) {
  if (!error) return null;
  const cause = error.cause ?? error;
  const message = String(cause?.message ?? cause);
  const stack = String(cause?.stack ?? '').split('\n').filter((row) => /^\s+at /.test(row)).slice(0, 8).join('\n');
  return { failure: error.failureType ?? null, kind: cause?.name ?? typeof cause, message, stack };
}

export default async function* report(source) {
  for await (const event of source) {
    if (event.type !== 'test:pass' && event.type !== 'test:fail') continue;
    const data = event.data;
    yield JSON.stringify({
      passed: event.type === 'test:pass',
      name: data.name,
      nesting: data.nesting,
      file: data.file ?? null,
      line: data.line ?? null,
      suite: data.details?.type === 'suite',
      skip: data.skip !== undefined && data.skip !== false,
      todo: data.todo !== undefined && data.todo !== false,
      reason: typeof data.skip === 'string' ? data.skip : typeof data.todo === 'string' ? data.todo : null,
      ms: data.details?.duration_ms ?? null,
      error: event.type === 'test:fail' ? describe(data.details?.error) : null,
    }) + '\n';
  }
}
