import {homedir} from 'node:os';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

// Set the override only to a trusted checkout. This imports executable code.
const pack = process.env.FRONTEND_NICHE_DIR || resolve(homedir(), 'projects/frontend-niche-skills');
await import(pathToFileURL(resolve(pack, 'tools/ui-audit/audit.mjs')).href);
