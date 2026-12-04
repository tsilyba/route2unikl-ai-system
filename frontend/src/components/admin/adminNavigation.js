// frontend/src/components/admin/adminNavigation.js
//
// Single source of truth for the Admin area's modules: sidebar items, page titles
// and the dashboard's management overview. Plain JavaScript (no React), so it can
// be tested with Node's built-in test runner:
//   node --test src/components/admin/adminNavigation.test.js
//
// Only modules with `available: true` have a route (all of them since Admin Batch 2). Planned modules have
// no path, are rendered as disabled "Coming soon" items, and must not look
// functional until their milestone is implemented. A module with `detailTitle`
// also has one-level detail pages under its path (e.g. /admin/users/:uid).

export const ADMIN_DASHBOARD_PATH = '/admin/dashboard';
export const ADMIN_USERS_PATH = '/admin/users';
export const ADMIN_PROGRAMMES_PATH = '/admin/programmes';
export const ADMIN_DRAFTS_PATH = '/admin/programme-drafts';
export const ADMIN_CRITERIA_PATH = '/admin/criteria';
export const ADMIN_RESOURCES_PATH = '/admin/resources';
export const ADMIN_SYSTEM_PATH = '/admin/system';
export const ADMIN_AUDIT_PATH = '/admin/audit';
export const ADMIN_NOT_FOUND_TITLE = 'Page not found';

const item = (fields) => Object.freeze({ available: true, ...fields });

export const ADMIN_NAV_ITEMS = Object.freeze([
  item({ key: 'dashboard', label: 'Dashboard', milestone: 'M2', section: 'overview', path: ADMIN_DASHBOARD_PATH,
    icon: 'dashboard', description: 'Database statistics and your access status.' }),
  item({ key: 'audit', label: 'Change History', milestone: 'M4', section: 'overview', path: ADMIN_AUDIT_PATH,
    icon: 'clock', description: 'Every programme and draft change, with search and filters.' }),
  item({ key: 'users', label: 'Manage Users', milestone: 'M3', section: 'management', path: ADMIN_USERS_PATH,
    detailTitle: 'User Details', icon: 'users',
    description: 'View accounts; disable, enable or delete student accounts (local emulator only).' }),
  item({ key: 'programmes', label: 'Manage Programmes', milestone: 'M4', section: 'management',
    path: ADMIN_PROGRAMMES_PATH, detailTitle: 'Programme Details', icon: 'programmes',
    description: 'View the programme catalogue; edit details, intakes, eligibility rules and resources, archive or reactivate (changes: local emulator only).' }),
  item({ key: 'drafts', label: 'Programme Drafts', milestone: 'M4', section: 'management', path: ADMIN_DRAFTS_PATH,
    detailTitle: 'Draft Details', icon: 'programmes',
    description: 'Prepare new programmes as checked drafts; publishing is not available yet.' }),
  item({ key: 'criteria', label: 'Programme Criteria', milestone: 'M5', section: 'management', path: ADMIN_CRITERIA_PATH,
    icon: 'criteria', description: 'Review eligibility rules across programmes; edit them per programme.' }),
  item({ key: 'resources', label: 'Preparatory Resources', milestone: 'M6', section: 'management',
    path: ADMIN_RESOURCES_PATH, icon: 'resources',
    description: 'Review, edit and check preparation resources across programmes.' }),
  item({ key: 'system', label: 'System Information', milestone: 'M7', section: 'management', path: ADMIN_SYSTEM_PATH,
    icon: 'system', description: 'System status, reference-data versions and announcements.' }),
]);

// Modules shown as disabled "Coming soon" entries.
export const getUpcomingModules = () => ADMIN_NAV_ITEMS.filter((item) => !item.available);

// Sidebar groups, in order.
export const getNavSection = (section) => ADMIN_NAV_ITEMS.filter((item) => item.section === section);

// Label shown on a disabled module, e.g. "Coming soon · M4".
export const getComingSoonLabel = (item) => `Coming soon · ${item.milestone}`;

const normalisePath = (pathname) => {
  const trimmed = (pathname || '').replace(/\/+$/, '');
  return trimmed === '' ? '/' : trimmed;
};

// True for exactly one path segment below the module path, e.g. /admin/users/abc.
const isDetailPath = (item, path) => {
  if (!item.detailTitle || !path.startsWith(`${item.path}/`)) return false;
  const rest = path.slice(item.path.length + 1);
  return rest.length > 0 && !rest.includes('/');
};

// Returns the available module matching the current path (its page or a detail
// page), or null. "/admin" counts as the dashboard because it redirects there.
export const findAdminNavItem = (pathname) => {
  const path = normalisePath(pathname);
  const target = path === '/admin' ? ADMIN_DASHBOARD_PATH : path;
  return ADMIN_NAV_ITEMS.find((item) => item.available && (item.path === target || isDetailPath(item, target))) ?? null;
};

// Header title for the current admin path.
export const getAdminPageTitle = (pathname) => {
  const path = normalisePath(pathname);
  const target = path === '/admin' ? ADMIN_DASHBOARD_PATH : path;
  const item = findAdminNavItem(target);
  if (!item) return ADMIN_NOT_FOUND_TITLE;
  return item.path === target ? item.label : item.detailTitle;
};
