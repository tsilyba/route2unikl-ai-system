// frontend/src/components/admin/adminNavigation.test.js
//
// Tests for the Admin module configuration. No browser or Firebase.
// Run from the frontend folder:
//   node --test src/components/admin/adminNavigation.test.js
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import {
  ADMIN_AUDIT_PATH,
  ADMIN_CRITERIA_PATH,
  ADMIN_DASHBOARD_PATH,
  ADMIN_DRAFTS_PATH,
  ADMIN_NAV_ITEMS,
  ADMIN_NOT_FOUND_TITLE,
  ADMIN_PROGRAMMES_PATH,
  ADMIN_RESOURCES_PATH,
  ADMIN_SYSTEM_PATH,
  ADMIN_USERS_PATH,
  findAdminNavItem,
  getAdminPageTitle,
  getNavSection,
  getUpcomingModules,
} from './adminNavigation.js';

describe('Admin module configuration', () => {
  test('lists every module with its milestone', () => {
    assert.deepEqual(
      ADMIN_NAV_ITEMS.map((item) => [item.key, item.label, item.milestone]),
      [
        ['dashboard', 'Dashboard', 'M2'],
        ['audit', 'Change History', 'M4'],
        ['users', 'Manage Users', 'M3'],
        ['programmes', 'Manage Programmes', 'M4'],
        ['drafts', 'Programme Drafts', 'M4'],
        ['criteria', 'Programme Criteria', 'M5'],
        ['resources', 'Preparatory Resources', 'M6'],
        ['system', 'System Information', 'M7'],
      ]
    );
  });

  test('keys, labels and paths are unique, and every module has an icon, description and section', () => {
    for (const field of ['key', 'label', 'path']) {
      assert.equal(new Set(ADMIN_NAV_ITEMS.map((i) => i[field])).size, ADMIN_NAV_ITEMS.length, field);
    }
    for (const item of ADMIN_NAV_ITEMS) {
      assert.ok(item.icon, `${item.key} icon`);
      assert.ok(item.description, `${item.key} description`);
      assert.ok(['overview', 'management'].includes(item.section), `${item.key} section`);
    }
  });

  test('Manage Users is not described as read-only (M3C)', () => {
    const users = ADMIN_NAV_ITEMS.find((item) => item.key === 'users');
    assert.doesNotMatch(users.description, /read-only/i);
    assert.match(users.description, /disable, enable or delete student accounts \(local emulator only\)/);
  });

  test('the configuration cannot be modified at runtime', () => {
    assert.ok(Object.isFrozen(ADMIN_NAV_ITEMS));
    assert.ok(ADMIN_NAV_ITEMS.every((item) => Object.isFrozen(item)));
  });

  test('sidebar sections', () => {
    assert.deepEqual(getNavSection('overview').map((i) => i.key), ['dashboard', 'audit']);
    assert.deepEqual(getNavSection('management').map((i) => i.key),
      ['users', 'programmes', 'drafts', 'criteria', 'resources', 'system']);
  });
});

describe('Available modules (Admin Batch 2: every module)', () => {
  test('every module is available at its path and none is "coming soon"', () => {
    assert.deepEqual(ADMIN_NAV_ITEMS.map((i) => [i.key, i.available, i.path]), [
      ['dashboard', true, ADMIN_DASHBOARD_PATH],
      ['audit', true, ADMIN_AUDIT_PATH],
      ['users', true, ADMIN_USERS_PATH],
      ['programmes', true, ADMIN_PROGRAMMES_PATH],
      ['drafts', true, ADMIN_DRAFTS_PATH],
      ['criteria', true, ADMIN_CRITERIA_PATH],
      ['resources', true, ADMIN_RESOURCES_PATH],
      ['system', true, ADMIN_SYSTEM_PATH],
    ]);
    assert.deepEqual(getUpcomingModules(), []);
    assert.equal(ADMIN_DRAFTS_PATH, '/admin/programme-drafts');
  });
});

describe('Active navigation and page titles', () => {
  test('dashboard paths resolve to the dashboard item', () => {
    for (const path of ['/admin/dashboard', '/admin/dashboard/', '/admin', '/admin/']) {
      assert.equal(findAdminNavItem(path)?.key, 'dashboard', path);
    }
  });

  test('modules and their detail pages resolve to their item', () => {
    const cases = {
      users: ['/admin/users', '/admin/users/', '/admin/users/abc123', '/admin/users/abc_DEF-9/'],
      programmes: ['/admin/programmes', '/admin/programmes/unikl_miit_diploma_it'],
      drafts: ['/admin/programme-drafts', '/admin/programme-drafts/unikl_new_draft'],
      criteria: ['/admin/criteria'], resources: ['/admin/resources'], system: ['/admin/system'], audit: ['/admin/audit'],
    };
    for (const [key, paths] of Object.entries(cases)) {
      for (const path of paths) assert.equal(findAdminNavItem(path)?.key, key, path);
    }
  });

  test('nested, unknown or detail paths of modules without details resolve to no item', () => {
    for (const path of ['/admin/usersx', '/admin/users/abc/extra', '/admin/programmes/x/y', '/admin/criteria/x',
      '/admin/system/x', '/admin/audit/x', '/admin/unknown', '/admin/dashboard/x', '/dashboard', '/', '', undefined]) {
      assert.equal(findAdminNavItem(path), null, String(path));
    }
  });

  test('page titles resolve and fall back to "Page not found"', () => {
    assert.equal(getAdminPageTitle('/admin'), 'Dashboard');
    assert.equal(getAdminPageTitle('/admin/users/abc123'), 'User Details');
    assert.equal(getAdminPageTitle('/admin/programmes/unikl_miit_diploma_it'), 'Programme Details');
    assert.equal(getAdminPageTitle('/admin/programme-drafts/unikl_x'), 'Draft Details');
    assert.equal(getAdminPageTitle('/admin/criteria'), 'Programme Criteria');
    assert.equal(getAdminPageTitle('/admin/system'), 'System Information');
    assert.equal(getAdminPageTitle('/admin/audit'), 'Change History');
    assert.equal(ADMIN_NOT_FOUND_TITLE, 'Page not found');
    for (const path of ['/admin/users/abc/extra', '/admin/system/x', '/admin/anything/else']) {
      assert.equal(getAdminPageTitle(path), ADMIN_NOT_FOUND_TITLE, path);
    }
  });
});
