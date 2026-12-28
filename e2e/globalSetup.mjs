import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '..');
const PYTHON = path.join(REPO_ROOT, 'backend', '.venv', 'Scripts', 'python.exe');
const SCRIPT = path.join(__dirname, 'helpers', 'firebaseAdmin.py');

export function runAdminHelper(args) {
  const out = execFileSync(PYTHON, [SCRIPT, ...args], {
    cwd: REPO_ROOT,
    encoding: 'utf-8',
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  return JSON.parse(out.trim());
}

export function loadE2EState() {
  const statePath = path.join(__dirname, '.e2e-state.json');
  return JSON.parse(fs.readFileSync(statePath, 'utf-8'));
}

export default async function globalSetup() {
  const result = runAdminHelper(['setup']);
  console.log(`[E2E globalSetup] Created ${result.created} disposable test accounts (runId=${result.runId})`);
}
