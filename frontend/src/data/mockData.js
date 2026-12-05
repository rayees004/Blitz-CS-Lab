import {
  LayoutGrid, GraduationCap, FlaskConical, BookOpen, Trophy, TrendingUp, Award,
  FileBadge, User, Users, Layers, ClipboardList, Wallet, Activity, BarChart3,
  ScrollText, RotateCcw, Target, BookMarked, PlayCircle, FolderOpen
} from "lucide-react";

export const LABS = [];

export const CATEGORIES = [
  { name: "Web Security", labs: 9, pct: 44, diff: "Mixed" },
  { name: "Bug Bounty", labs: 6, pct: 10, diff: "Mixed" },
  { name: "API Security", labs: 7, pct: 20, diff: "Intermediate" },
  { name: "Authentication", labs: 6, pct: 55, diff: "Mixed" },
  { name: "Network Security", labs: 5, pct: 0, diff: "Advanced" },
  { name: "OSINT", labs: 4, pct: 25, diff: "Beginner" },
  { name: "Cryptography", labs: 5, pct: 0, diff: "Intermediate" },
  { name: "Cloud Security", labs: 5, pct: 0, diff: "Advanced" },
  { name: "Advanced Web Security", labs: 3, pct: 0, diff: "Advanced" },
];

export const CLASSES = [
  { name: "Bug Bounty Batch 01", students: 32, labs: 25, materials: 18, pct: 42, fee: "PAID" },
  { name: "Web Security — Evening", students: 24, labs: 18, materials: 12, pct: 61, fee: "DUE" },
  { name: "API Security Intensive", students: 15, labs: 14, materials: 9, pct: 30, fee: "PARTIAL" },
  { name: "OSINT Fundamentals", students: 28, labs: 10, materials: 7, pct: 78, fee: "PAID" },
];

export const NAV_STUDENT = [
  { label: "Dashboard", icon: LayoutGrid, key: "dashboard" },
  { label: "Learning", icon: GraduationCap, key: "learning" },
  { label: "Labs", icon: FlaskConical, key: "labs" },
  { label: "Attendance Log", icon: ClipboardList, key: "attendance" },
  { label: "Study Materials", icon: BookOpen, key: "materials" },
  { label: "Progress", icon: TrendingUp, key: "progress" },
  { label: "Leaderboard", icon: Trophy, key: "leaderboard" },
  { label: "Certificates", icon: FileBadge, key: "certificates" },
];

export const NAV_ADMIN = [
  { label: "Dashboard", icon: LayoutGrid, key: "a-dashboard" },
  { label: "Classes", icon: GraduationCap, key: "a-classes" },
  { label: "Students", icon: Users, key: "a-students" },
  { label: "Courses", icon: BookMarked, key: "a-subjects" },
  { label: "Labs", icon: FlaskConical, key: "a-labs" },
  { label: "Attend Lab", icon: PlayCircle, key: "a-attend-lab" },
  { label: "Subject Analysis", icon: BarChart3, key: "a-subject-analysis" },
  { label: "Study Materials", icon: BookOpen, key: "a-materials" },
  { label: "Activity", icon: Activity, key: "a-activity" },
  { label: "Audit Logs", icon: ScrollText, key: "a-audit" },
  { label: "Retake Requests", icon: RotateCcw, key: "a-retakes" },
];

// Instructors also get "My Labs": labs they created or were given edit access to
export const NAV_INSTRUCTOR = NAV_ADMIN.flatMap((item) =>
  item.key === "a-labs" ? [item, { label: "My Labs", icon: FolderOpen, key: "a-my-labs" }] : [item]
);
