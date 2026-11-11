import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
const source = await readFile(
  new URL('../../docs/openapi.json', import.meta.url),
);
const schema = JSON.parse(source);
const methods = new Set([
  'get',
  'post',
  'put',
  'patch',
  'delete',
  'head',
  'options',
]);
const operations = {};
for (const [path, entries] of Object.entries(schema.paths)) {
  for (const [method, spec] of Object.entries(entries)) {
    if (!methods.has(method)) continue;
    if (!spec.operationId || operations[spec.operationId])
      throw new Error('Missing or duplicate operation identifier');
    operations[spec.operationId] = {
      method: method.toUpperCase(),
      path,
      parameters: [
        ...(entries.parameters ?? []),
        ...(spec.parameters ?? []),
      ].map(({ name, in: location, required }) => ({
        name,
        location,
        required: !!required,
      })),
      security: spec.security ?? schema.security ?? [],
    };
  }
}
const content =
  JSON.stringify(
    {
      source: 'docs/openapi.json',
      sha256: createHash('sha256').update(source).digest('hex'),
      operations,
    },
    null,
    2,
  ) + '\n';
const destination = new URL('../src/services/operations.json', import.meta.url);
if (process.argv.includes('--write')) await writeFile(destination, content);
else if ((await readFile(destination, 'utf8')) !== content)
  throw new Error(
    'Backend contract changed. Run npm run contract:update after review.',
  );
console.log(
  `${Object.keys(operations).length} backend operations verified; plain JSON, no generated types.`,
);
