import React, { useState } from "react";
import {
  FlaskConical, BookOpen, ClipboardList, Wallet, Activity,
  BarChart3, ScrollText, Target, TrendingUp,
  Trophy, Award, FileBadge, User, ShieldAlert, ArrowLeft
} from "lucide-react";

import { C, sans } from "./src/constants/theme";
import { NAV_STUDENT, NAV_ADMIN, NAV_INSTRUCTOR } from "./src/data/mockData";
import SmartSidebar from "./src/components/smart/SmartSidebar";
import SmartTopbar from "./src/components/smart/SmartTopbar";
import Login from "./src/components/auth/Login";
import UserAgreementModal from "./src/components/auth/UserAgreementModal";
import Placeholder from "./src/components/common/Placeholder";

import { acceptUserPolicy, logoutUser, fetchCurrentSession, clearLegacyStorage } from "./src/api/auth";

// Student Views
import StudentDashboard from "./src/components/student/StudentDashboard";
import Learning from "./src/components/student/Learning";
import LabExplorer from "./src/components/student/LabExplorer";
import LabDetail from "./src/components/student/LabDetail";
import LabSubmittedModal from "./src/components/student/LabSubmittedModal";
import Materials from "./src/components/student/Materials";
import StudentCertificates from "./src/components/student/StudentCertificates";

// Admin Views
import AdminDashboard from "./src/components/admin/AdminDashboard";
import AdminStudents from "./src/components/admin/AdminStudents";
import AdminClasses from "./src/components/admin/AdminClasses";
import AdminSubjects from "./src/components/admin/AdminSubjects";
import AdminLabs from "./src/components/admin/AdminLabs";
import AdminMaterials from "./src/components/admin/AdminMaterials";
import AdminActivity from "./src/components/admin/AdminActivity";
import AdminAuditLogs from "./src/components/admin/AdminAuditLogs";
import AdminRetakeRequests from "./src/components/admin/AdminRetakeRequests";
import AdminAttendLabView from "./src/components/admin/AdminAttendLabView";
import AdminSubjectLabAnalysis from "./src/components/admin/AdminSubjectLabAnalysis";
import StudentProgressView from "./src/components/student/StudentProgressView";
import StudentAttendanceLog from "./src/components/student/StudentAttendanceLog";
import StudentLeaderboard from "./src/components/student/StudentLeaderboard";

// Export modular subcomponents for external consumption
export { default as SmartSidebar } from "./src/components/smart/SmartSidebar";
export { default as SmartTopbar } from "./src/components/smart/SmartTopbar";
export { default as Login } from "./src/components/auth/Login";
export { default as Btn } from "./src/components/common/Btn";
export { default as Panel } from "./src/components/common/Panel";
export { default as Badge, DiffBadge } from "./src/components/common/Badge";
export { default as ProgressBar } from "./src/components/common/ProgressBar";
export { default as StatCard } from "./src/components/common/StatCard";
export { default as Placeholder } from "./src/components/common/Placeholder";
export { default as StudentDashboard } from "./src/components/student/StudentDashboard";
export { default as Learning } from "./src/components/student/Learning";
export { default as LabExplorer } from "./src/components/student/LabExplorer";
export { default as LabCard } from "./src/components/student/LabCard";
export { default as LabDetail } from "./src/components/student/LabDetail";
export { default as Materials } from "./src/components/student/Materials";
export { default as AdminDashboard } from "./src/components/admin/AdminDashboard";
export { default as AdminStudents } from "./src/components/admin/AdminStudents";
export { default as AdminClasses } from "./src/components/admin/AdminClasses";
export { default as AdminSubjects } from "./src/components/admin/AdminSubjects";
export { default as AdminLabs } from "./src/components/admin/AdminLabs";
export { default as AdminMaterials } from "./src/components/admin/AdminMaterials";
export * from "./src/constants/theme";
export * from "./src/data/mockData";

export default function BlitzCyberLab() {
  const [currentUser, setCurrentUser] = useState(null);
  const [authChecking, setAuthChecking] = useState(true);
  const [stage, setStage] = useState("login");
  const [studentPage, setStudentPage] = useState("dashboard");
  const [adminPage, setAdminPage] = useState("a-dashboard");
  const [activeLab, setActiveLab] = useState(null);
  // Result of a lab that was just submitted; shows the success popup on the labs list
  const [submittedLab, setSubmittedLab] = useState(null);

  const [sessionNotice, setSessionNotice] = useState(null);
  const [policySubmitting, setPolicySubmitting] = useState(false);
  const [policyError, setPolicyError] = useState(null);

  React.useEffect(() => {
    clearLegacyStorage();

    // 1. Listen for global session expiry / 401 unauthorized events
    const handleAuthExpired = () => {
      setCurrentUser(null);
      setPolicyError(null);
      setSessionNotice("Your session has expired. Please log in again to continue.");
      setStage("login");
    };

    const handlePolicyRequired = () => {
      setPolicyError(null);
      setCurrentUser((prev) => (prev ? { ...prev, has_accepted_policy: false } : prev));
    };

    window.addEventListener("blitz:auth_expired", handleAuthExpired);
    window.addEventListener("blitz:policy_required", handlePolicyRequired);

    // 2. On app load/refresh, hydrate session from HttpOnly cookie via backend
    let mounted = true;
    fetchCurrentSession().then(({ valid, user }) => {
      if (!mounted) return;
      if (valid && user) {
        setCurrentUser(user);
        setStage(user.user_type === "admin" || user.user_type === "instructor" ? "admin" : "student");
      } else {
        setCurrentUser(null);
        setStage("login");
      }
      setAuthChecking(false);
    });

    return () => {
      mounted = false;
      window.removeEventListener("blitz:auth_expired", handleAuthExpired);
      window.removeEventListener("blitz:policy_required", handlePolicyRequired);
    };
  }, []);

  const handleLogin = (role, user) => {
    setSessionNotice(null);
    setPolicyError(null);
    if (user) {
      setCurrentUser(user);
      // Strictly enforce role-based entry:
      // - Student -> only access to student panel only
      // - Instructor -> admin dashboard access
      // - Admin -> admin dashboard access (& django admin panel access)
      if (user.user_type === "student") {
        setStage("student");
      } else {
        setStage("admin");
      }
    } else {
      setStage(role);
    }
  };

  const handleAcceptPolicy = async () => {
    setPolicySubmitting(true);
    setPolicyError(null);
    try {
      const res = await acceptUserPolicy();
      const updatedUser = res.user || (currentUser ? { ...currentUser, has_accepted_policy: true } : null);
      setCurrentUser(updatedUser);
      if (updatedUser?.user_type === "student") {
        setStage("student");
      } else if (updatedUser) {
        setStage("admin");
      }
    } catch (err) {
      setPolicyError(err.message || "Unable to accept the User Agreement. Please try again.");
    } finally {
      setPolicySubmitting(false);
    }
  };

  const handleDeclinePolicy = async () => {
    setPolicySubmitting(true);
    setPolicyError(null);
    try {
      await logoutUser();
    } finally {
      setPolicySubmitting(false);
      setCurrentUser(null);
      setSessionNotice("You must accept the Cyber E-Lab User Agreement & Acceptable Use Policy to use the platform.");
      setStage("login");
    }
  };

  const handleLogout = async () => {
    await logoutUser();
    setCurrentUser(null);
    setSessionNotice(null);
    setStage("login");
  };

  const goLab = (page, lab) => {
    if (lab) setActiveLab(lab);
    setStudentPage(page);
  };

  // ─── STRICT ACCESS CONTROL GUARDS ───
  // 1. Student: ONLY has access to the student panel. Cannot access admin stage.
  // 2. Instructor: Access to admin dashboard.
  // 3. Admin: Access to admin dashboard AND django admin panel available (can also preview student panel).
  const isStudent = currentUser?.user_type === "student";
  const isInstructor = currentUser?.user_type === "instructor";
  const isAdmin = currentUser?.user_type === "admin" || Boolean(currentUser?.is_superuser);

  // If a student somehow lands on "admin" stage, strictly redirect to "student"
  const effectiveStage = stage === "admin" && isStudent ? "student" : stage;

  // View toggle for admin users wanting to preview student experience
  const handleToggleAdminView = () => {
    if (isAdmin) {
      setStage(stage === "admin" ? "student" : "admin");
    }
  };

  if (authChecking) {
    return (
      <div
        style={{
          fontFamily: sans,
          background: C.bg,
          color: C.mid,
          height: "100vh",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontSize: 13,
        }}
      >
        Loading session...
      </div>
    );
  }

  if (effectiveStage === "login") {
    return (
      <div style={{ fontFamily: sans }}>
        <Login onLogin={handleLogin} initialNotice={sessionNotice} />
      </div>
    );
  }

  // Mandatory User Agreement gate: platform cannot be entered or used until accepted
  if (currentUser && !currentUser.has_accepted_policy) {
    return (
      <div style={{ fontFamily: sans }}>
        <Login onLogin={handleLogin} initialNotice={sessionNotice} />
        <UserAgreementModal
          mode="gate"
          user={currentUser}
          onAccept={handleAcceptPolicy}
          onDecline={handleDeclinePolicy}
          loading={policySubmitting}
          error={policyError}
        />
      </div>
    );
  }

  if (effectiveStage === "admin") {
    const pages = {
      "a-dashboard": <AdminDashboard onNavigate={setAdminPage} currentUser={currentUser} />,
      "a-students": <AdminStudents currentUser={currentUser} />,
      "a-classes": <AdminClasses />,
      "a-subjects": <AdminSubjects />,
      "a-labs": <AdminLabs key="all-labs" onOpenAddModal={() => setAdminPage("a-dashboard")} />,
      "a-my-labs": <AdminLabs key="my-labs" mode="mine" />,
      "a-attend-lab": <AdminAttendLabView currentUser={currentUser} onNavigate={setAdminPage} />,
      "a-subject-analysis": <AdminSubjectLabAnalysis currentUser={currentUser} />,
      "a-materials": <AdminMaterials />,
      "a-activity": <AdminActivity onSelectStudent={() => setAdminPage("a-students")} />,
      "a-audit": <AdminAuditLogs />,
      "a-retakes": <AdminRetakeRequests currentUser={currentUser} onNavigate={setAdminPage} />,
    };

    const userFullName = currentUser?.first_name
      ? `${currentUser.first_name} ${currentUser.last_name || ""}`.trim()
      : (currentUser?.username || (isAdmin ? "Admin" : "Instructor"));

    const roleTitle = isAdmin ? "Platform Administrator" : "Instructor / Faculty";

    return (
      <div
        className="smart-shell smart-ui"
        style={{ fontFamily: sans, display: "flex", height: "100vh", color: C.hi, overflow: "hidden" }}
      >
        <SmartSidebar
          items={isInstructor ? NAV_INSTRUCTOR : NAV_ADMIN}
          active={adminPage}
          onSelect={setAdminPage}
          onSignOut={handleLogout}
          onToggleView={isAdmin ? handleToggleAdminView : null}
          viewMode="admin"
          tagline={isAdmin ? "Admin Console" : "Instructor Console"}
          canAccessDjangoAdmin={isAdmin}
          djangoAdminUrl={currentUser?.admin_url || ""}
        />
        <div style={{ flex: 1, display: "flex", flexDirection: "column", minWidth: 0, height: "100%" }}>
          <SmartTopbar
            name={userFullName}
            role={roleTitle}
            userType={isAdmin ? "admin" : "instructor"}
            canAccessDjangoAdmin={isAdmin}
            djangoAdminUrl={currentUser?.admin_url || ""}
            onPreviewStudent={isAdmin ? handleToggleAdminView : null}
          />
          <div style={{ flex: 1, overflow: "hidden" }}>{pages[adminPage]}</div>
        </div>
      </div>
    );
  }

  // ─── Student Stage ───
  // (Available to Students, and Admins who toggle to preview student experience)
  const pages = {
    dashboard: <StudentDashboard onNavigate={setStudentPage} />,
    learning: <Learning go={goLab} onSelect={setStudentPage} />,
    labs: <LabExplorer go={goLab} />,
    "lab-detail": (
      <LabDetail
        lab={activeLab}
        back={() => setStudentPage("labs")}
        onSubmitted={(result) => {
          setSubmittedLab(result);
          setStudentPage("labs");
        }}
      />
    ),
    attendance: <StudentAttendanceLog />,
    materials: <Materials />,
    progress: <StudentProgressView go={goLab} />,
    leaderboard: <StudentLeaderboard />,
    certificates: <StudentCertificates currentUser={currentUser} go={goLab} />,
  };

  const studentFullName = currentUser?.first_name
    ? `${currentUser.first_name} ${currentUser.last_name || ""}`.trim()
    : (currentUser?.username || "Student");

  return (
    <div
      className="smart-shell smart-ui"
      style={{ fontFamily: sans, display: "flex", height: "100vh", color: C.hi, overflow: "hidden" }}
    >
      <SmartSidebar
        items={NAV_STUDENT}
        active={studentPage === "lab-detail" ? "labs" : studentPage}
        onSelect={setStudentPage}
        onSignOut={handleLogout}
        onToggleView={isAdmin ? handleToggleAdminView : null}
        viewMode="student"
      />
      <div style={{ flex: 1, display: "flex", flexDirection: "column", minWidth: 0, height: "100%" }}>
        {/* Banner if Platform Admin is previewing Student Panel */}
        {isAdmin && (
          <div
            style={{
              background: "rgba(240, 180, 41, 0.12)",
              borderBottom: "1px solid rgba(240, 180, 41, 0.35)",
              padding: "7px 22px",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              fontSize: 12.5,
              color: "#fbbf24",
              flexShrink: 0,
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <ShieldAlert size={14} color="#f59e0b" />
              <span>
                <strong>Administrator Preview Mode:</strong> You are viewing the Student Panel as a Platform Administrator.
              </span>
            </div>
            <button
              type="button"
              onClick={handleToggleAdminView}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 5,
                background: C.panel3,
                border: `1px solid rgba(240, 180, 41, 0.5)`,
                color: "#fde68a",
                borderRadius: 5,
                padding: "3px 9px",
                fontSize: 11.5,
                fontWeight: 600,
                cursor: "pointer",
              }}
            >
              <ArrowLeft size={12} />
              Return to Admin Dashboard
            </button>
          </div>
        )}

        {studentPage !== "lab-detail" && (
          <SmartTopbar
            name={studentFullName}
            role={isAdmin ? "Administrator (Previewing Student)" : "Student"}
            userType={isStudent ? "student" : "admin"}
          />
        )}
        <div style={{ flex: 1, overflow: "hidden" }}>{pages[studentPage]}</div>
      </div>

      {submittedLab && (
        <LabSubmittedModal result={submittedLab} onClose={() => setSubmittedLab(null)} />
      )}
    </div>
  );
}
