import { runAdminHelper } from './globalSetup.mjs';

export default async function globalTeardown() {
  const result = runAdminHelper(['cleanup']);
  console.log(
    `[E2E globalTeardown] Deleted ${result.deletedUsers} disposable test accounts; remaining Auth users: ${result.remainingAuthUsers}`
  );
}
