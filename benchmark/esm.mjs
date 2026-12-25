// The host reads only the pinned runtime. Guest modules are supplied as strings.
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { posix } from 'node:path';
import { QuickJS, EvalFlags } from 'quickjs-wasi';

const require = createRequire(import.meta.url);
const wasm = await WebAssembly.compile(readFileSync(require.resolve('quickjs-wasi/quickjs.wasm')));
const {sources, tests} = JSON.parse(readFileSync(0, 'utf8'));
const modules = new Map(Object.entries(sources));

async function run(program) {
  let end = Date.now() + 1200;
  const vm = await QuickJS.create({
    wasm,
    memoryLimit: 16 * 1024 * 1024,
    interruptHandler: () => Date.now() > end,
    moduleLoader: {
      normalize(base, name) {
        if (!/^\.\.?\//.test(name)) throw new Error('Relative imports only');
        return posix.join(posix.dirname(base), name);
      },
      load(name) {
        if (!modules.has(name)) throw new Error('No such module');
        return modules.get(name);
      }
    }
  });
  try {
    const promise = vm.evalCode(program, '_check.mjs', EvalFlags.TYPE_MODULE);
    vm.executePendingJobs();
    if (!promise.promiseState) return false;
    const result = await vm.resolvePromise(promise);
    if ('error' in result) return false;
    const output = result.value.getProp('default');
    return output.isBool && output.toBoolean();
  } catch {
    return false;
  } finally {
    vm.dispose();
  }
}

const results = Object.create(null);
for (const [key, program] of Object.entries(tests)) results[key] = await run(program);
process.stdout.write(JSON.stringify(results));
