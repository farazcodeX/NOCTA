import { readFile } from 'node:fs/promises';
import openapiTS, { astToString, COMMENT_HEADER } from 'openapi-typescript';
const generated =
  COMMENT_HEADER +
  astToString(
    await openapiTS(new URL('../../docs/openapi.json', import.meta.url)),
  );
const committed = await readFile(
  new URL('../src/api/generated/schema.ts', import.meta.url),
  'utf8',
);
if (committed !== generated) {
  console.error(
    'API types differ from docs/openapi.json. Run npm run api:generate.',
  );
  process.exitCode = 1;
} else console.log('API types match the backend OpenAPI specification.');
