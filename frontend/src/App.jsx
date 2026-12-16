// frontend/src/App.jsx
import { BrowserRouter, Routes, Route, Navigate, Outlet } from 'react-router-dom';

// 1. Updated Auth Imports
import Login from './pages/auth/Login';
import Register from './pages/auth/Register';
import ForgotPassword from './pages/auth/ForgotPassword';
import Layout from './components/Layout';
import AllPrograms from './pages/user/AllPrograms';
import Announcements from './pages/user/Announcements';
import CompleteProfile from './pages/user/CompleteProfile';
import Profile from './pages/user/Profile';
import Dashboard from './pages/user/Dashboard';
import LandingPage from './pages/LandingPage';
import UploadResults from './pages/user/UploadResults';
import ManualGradeEntry from './pages/user/ManualGradeEntry';
import DummyAIAssessment from './pages/user/DummyAI';
import ProfileIngestion from './pages/user/ProfileIngestion';
import Recommendation from './pages/user/Recommendation';
import PreparationPlan from './pages/user/PreparationPlan';
import ProtectedAdminRoute from './components/ProtectedAdminRoute';
import AdminLayout, { AdminNotFound } from './components/admin/AdminLayout';
import AdminDashboard from './pages/admin/AdminDashboard';
import AdminUsers from './pages/admin/AdminUsers';
import AdminUserDetail from './pages/admin/AdminUserDetail';
import AdminProgrammes from './pages/admin/AdminProgrammes';
import AdminProgrammeDetail from './pages/admin/AdminProgrammeDetail';
import AdminProgrammeDrafts from './pages/admin/AdminProgrammeDrafts';
import AdminProgrammeDraftDetail from './pages/admin/AdminProgrammeDraftDetail';
import AdminCriteria from './pages/admin/AdminCriteria';
import AdminResources from './pages/admin/AdminResources';
import AdminSystem from './pages/admin/AdminSystem';
import AdminAudit from './pages/admin/AdminAudit';

function App() {
  return (
    <BrowserRouter>
      <Routes>
        {/* Student and public pages share the site Header and Footer */}
        <Route element={<Layout><Outlet /></Layout>}>
          <Route path="/" element={<LandingPage />} />

          {/* Auth Routes */}
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />

          {/* User Routes */}
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/all-programs" element={<AllPrograms />} />
          <Route path="/announcements" element={<Announcements />} />
          <Route path="/complete-profile" element={<CompleteProfile />} />
          <Route path="/profile" element={<Profile />} />
          <Route path="/profile-ingestion" element={<ProfileIngestion />} />
          <Route path="/upload-results" element={<UploadResults />} />
          <Route path="/manual-grade-entry" element={<ManualGradeEntry />} />
          <Route path="/ai-assessment" element={<DummyAIAssessment />} />
          <Route path="/recommendation" element={<Recommendation />} />
          <Route path="/preparation-plan" element={<PreparationPlan />} />

          {/* Catch-all for undefined routes */}
          <Route path="*" element={<h1 className="text-center mt-20 text-2xl font-bold text-gray-700">404 - Page Not Found</h1>} />
        </Route>

        {/* Admin area — its own layout (no student Header/Footer). Requires the Firebase
            custom claim `admin: true` (ProtectedAdminRoute) AND server confirmation via
            GET /api/admin/verify (AdminLayout) before any admin content is shown. */}
        <Route
          path="/admin"
          element={
            <ProtectedAdminRoute>
              <AdminLayout />
            </ProtectedAdminRoute>
          }
        >
          <Route index element={<Navigate to="dashboard" replace />} />
          <Route path="dashboard" element={<AdminDashboard />} />
          {/* Manage Users — read-only (M3A) */}
          <Route path="users" element={<AdminUsers />} />
          <Route path="users/:uid" element={<AdminUserDetail />} />
          {/* Manage Programmes (Admin Batch 1); changes only with the local emulators */}
          <Route path="programmes" element={<AdminProgrammes />} />
          <Route path="programmes/:programId" element={<AdminProgrammeDetail />} />
          {/* Admin Batch 2: drafts, M5 criteria, M6 resources, M7 system information, change history */}
          <Route path="programme-drafts" element={<AdminProgrammeDrafts />} />
          <Route path="programme-drafts/:draftId" element={<AdminProgrammeDraftDetail />} />
          <Route path="criteria" element={<AdminCriteria />} />
          <Route path="resources" element={<AdminResources />} />
          <Route path="system" element={<AdminSystem />} />
          <Route path="audit" element={<AdminAudit />} />
          <Route path="*" element={<AdminNotFound />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
