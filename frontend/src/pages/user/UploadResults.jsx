// frontend/src/pages/user/UploadResults.jsx
//
// SPM results entry for SPM leavers (route: /upload-results).
//
// Since Student Batch 1 the results are saved through the backend (PUT /api/me/academic-profile): the student chooses
// canonical SPM subjects and controlled grades, states the qualification, SPM year and intended intake, and confirms
// that every result is entered. firestore.rules no longer accept browser writes to results.
//
// Automatic reading of a result-slip image stays DISABLED (M1.5C deferred): the earlier browser-side Gemini call
// exposed an API key and was removed (Git history, commit 3c48bec). A server-side reading will need a provider-terms,
// privacy, age and consent review. Any reading stored by the server is only a draft that the student must review,
// correct and confirm here (components/student/AcademicProfilePage.jsx).
import Stepper from '../../components/Stepper';
import AcademicProfilePage from '../../components/student/AcademicProfilePage';

const UploadResults = () => (
  <AcademicProfilePage
    requiredRole="spm_leaver"
    studentType="spm_leaver"
    deniedMessage="Access Denied: This results page is strictly for SPM Leavers."
    title="Enter your SPM results."
    stepper={<Stepper currentStep={2} />}
    allowOcr
  />
);

export default UploadResults;
