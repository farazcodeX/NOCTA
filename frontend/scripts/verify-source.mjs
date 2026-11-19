import { readdir, readFile } from 'node:fs/promises';
import { execFileSync } from 'node:child_process';
const ignored = new Set([
  'node_modules',
  'dist',
  'test-results',
  'playwright-report',
  'playwright-report-m9',
  'test-results-m9',
  '.git',
]);
async function inspect(directory) {
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    if (ignored.has(entry.name)) continue;
    const path = `${directory}/${entry.name}`;
    if (entry.isDirectory()) await inspect(path);
    else {
      if (
        /\.(?:ts|tsx|mts|cts)$/.test(entry.name) ||
        /tsconfig/i.test(entry.name)
      )
        throw new Error(`Forbidden TypeScript source/configuration: ${path}`);
      if (/\.(?:js|mjs)$/.test(entry.name))
        execFileSync(process.execPath, ['--check', path], { stdio: 'pipe' });
    }
  }
}
await inspect('.');
const manifest = JSON.parse(await readFile('package.json', 'utf8'));
for (const name of Object.keys({
  ...manifest.dependencies,
  ...manifest.devDependencies,
}))
  if (/typescript|ts-node|tsx|^@types\//i.test(name))
    throw new Error(`Forbidden direct dependency: ${name}`);
console.log(
  'JavaScript-only source, configuration and direct dependencies verified. JSX syntax is validated by ESLint and Vite.',
);
