// frontend/src/pages/user/ManualGradeEntry.jsx
//
// Current-grade entry for Form 4 and Form 5 students (route: /manual-grade-entry).
//
// Since Student Batch 1 the grades are saved through the backend (PUT /api/me/academic-profile) with canonical SPM
// subjects, controlled grades, the expected SPM year, the intended intake and the student's confirmation that every
// subject is entered. firestore.rules no longer accept browser writes to results. Shared page:
// components/student/AcademicProfilePage.jsx.
import Stepper from '../../components/Stepper';
import AcademicProfilePage from '../../components/student/AcademicProfilePage';

const ManualGradeEntry = () => (
  <AcademicProfilePage
    requiredRole="form_4_5"
    studentType="form_4_5"
    deniedMessage="Access Denied: This manual entry page is strictly for Form 4 and Form 5 students."
    title="Enter Your Current School Grades"
    stepper={<Stepper currentStep={2} steps={['Interest', 'Enter Grades', 'AI Assessment', 'Recommendation', 'Preparation Plan']} />}
    allowOcr={false}
  />
);

export default ManualGradeEntry;
