import React, { useState } from "react";
import { ShieldCheck, FileText, CheckCircle2, AlertCircle, LogOut, X, Loader2 } from "lucide-react";
import { C, sans, mono } from "../../constants/theme";

const POLICY_SECTIONS = [
  {
    title: "1. Introduction",
    paragraphs: [
      "Welcome to Cyber E-Lab, an educational cybersecurity training platform designed to provide students with practical cybersecurity knowledge and hands-on laboratory experience.",
      "By accessing or using this platform, you agree to comply with the terms and conditions outlined in this User Agreement. If you do not agree with these terms, you must discontinue using the platform.",
    ],
  },
  {
    title: "2. Purpose of the Platform",
    paragraphs: [
      "Cyber E-Lab is developed exclusively for educational, training, and authorized cybersecurity research purposes.",
      "The platform provides:",
    ],
    bullets: [
      "Practical cybersecurity and ethical hacking laboratories.",
      "Vulnerable web application environments for security testing.",
      "Hands-on learning exercises and challenges.",
      "Video-based training sessions.",
      "Educational materials, including PDF, PPT, and document files.",
      "Student performance tracking and lab progress monitoring.",
      "Lab reports and practical assessment activities.",
    ],
  },
  {
    title: "3. User Account and Responsibilities",
    paragraphs: ["Users must:"],
    bullets: [
      "Provide accurate information during registration.",
      "Keep their login credentials confidential.",
      "Never share their account with unauthorized individuals.",
      "Access only the laboratories assigned to their account.",
      "Notify the administrator if they suspect unauthorized account access.",
      "Take responsibility for all activities performed through their account.",
    ],
    footer: "Each account is intended for individual use only.",
  },
  {
    title: "4. Authorized Use of Cybersecurity Labs",
    paragraphs: [
      "All cybersecurity laboratories available on Cyber E-Lab are intended strictly for educational and authorized testing purposes.",
      "Users must:",
    ],
    bullets: [
      "Perform security testing only within the designated lab environments.",
      "Follow the instructions and guidelines provided by instructors.",
      "Use cybersecurity tools responsibly.",
      "Practice ethical hacking principles.",
      "Respect the platform's infrastructure and security restrictions.",
    ],
    callout:
      "Important: Vulnerability testing outside the authorized laboratory environment is strictly prohibited unless the user has explicit permission from the relevant system owner.",
  },
  {
    title: "5. Prohibited Activities",
    paragraphs: ["Users are strictly prohibited from:"],
    numbered: [
      "Attempting to hack, exploit, or compromise the Cyber E-Lab platform itself.",
      "Accessing another student's account or personal information without authorization.",
      "Performing attacks against external websites, servers, or networks through the platform.",
      "Uploading malicious software, ransomware, viruses, or unauthorized scripts.",
      "Attempting SQL injection, brute-force attacks, or other exploitation techniques against production infrastructure.",
      "Bypassing authentication, authorization, or laboratory access restrictions.",
      "Modifying, deleting, or manipulating another user's lab data or progress.",
      "Copying, redistributing, or commercially exploiting platform materials without permission.",
      "Attempting to disrupt platform availability or performance.",
      "Using the platform for illegal, unethical, or harmful activities.",
    ],
    footer: "Violations may result in account suspension or permanent termination.",
  },
  {
    title: "6. Laboratory Access and Restrictions",
    bullets: [
      "Students may access only the laboratories assigned to them.",
      "Laboratory availability is controlled by the platform administrator.",
      "Some laboratories may have time, usage, or access restrictions.",
      "The administrator reserves the right to enable, disable, update, or remove laboratories.",
      "Users must not attempt to bypass laboratory restrictions.",
    ],
  },
  {
    title: "7. Monitoring and Activity Logging",
    paragraphs: [
      "To maintain platform security and monitor educational progress, Cyber E-Lab may collect and record:",
    ],
    bullets: [
      "User login and logout activities.",
      "Laboratory access history.",
      "Lab completion status and scores.",
      "Practical assessment results.",
      "User interactions and activities within the platform.",
      "Security-related events and suspicious activities.",
    ],
    footer:
      "This information may be accessed by authorized administrators and instructors for educational, operational, and security purposes.",
  },
  {
    title: "8. Intellectual Property Rights",
    paragraphs: [
      "All platform content, including laboratory materials, videos, documents, designs, source code, and educational resources, belongs to Cyber E-Lab or its respective content owners unless otherwise stated.",
      "Users are not permitted to:",
    ],
    bullets: [
      "Reproduce or distribute platform content without authorization.",
      "Sell or commercially reuse educational materials.",
      "Copy proprietary laboratory implementations.",
      "Claim ownership of platform resources.",
    ],
  },
  {
    title: "9. Privacy and Data Protection",
    paragraphs: [
      "Cyber E-Lab respects user privacy and takes reasonable measures to protect personal information.",
      "User information may be processed for:",
    ],
    bullets: [
      "Account management and authentication.",
      "Student progress tracking.",
      "Educational assessments.",
      "Platform security and maintenance.",
      "Administrative communication.",
    ],
    footer:
      "Personal information will be handled according to the platform's applicable Privacy Policy and legal requirements.",
  },
  {
    title: "10. Account Suspension and Termination",
    paragraphs: ["Cyber E-Lab administrators reserve the right to restrict, suspend, or terminate accounts if users:"],
    bullets: [
      "Violate this agreement.",
      "Attempt unauthorized access.",
      "Misuse cybersecurity laboratory environments.",
      "Share accounts without permission.",
      "Engage in activities that threaten platform security.",
      "Violate applicable laws or regulations.",
    ],
    footer: "The administrator may investigate suspicious activities before taking appropriate action.",
  },
  {
    title: "11. Disclaimer",
    paragraphs: [
      "Cyber E-Lab is an educational platform. The cybersecurity tools, vulnerable applications, and practical exercises are provided for learning and authorized testing.",
      "The platform does not authorize users to conduct illegal cyber activities.",
      "Users are solely responsible for ensuring that their activities comply with applicable laws and authorization requirements.",
      "Although reasonable efforts are made to maintain platform availability and security, uninterrupted access and error-free operation cannot be guaranteed.",
    ],
  },
  {
    title: "12. Limitation of Liability",
    paragraphs: [
      "To the extent permitted by applicable law, Cyber E-Lab and its operators shall not be responsible for damages arising from unauthorized use, misuse of educational resources, violations of this agreement, or activities conducted by users outside the authorized laboratory environments.",
      "Nothing in this agreement excludes liability that cannot legally be excluded.",
    ],
  },
  {
    title: "13. Changes to This Agreement",
    paragraphs: [
      "Cyber E-Lab reserves the right to modify or update this User Agreement whenever necessary.",
      "Updated terms will be published on the platform. Continued use of the platform after changes take effect constitutes acceptance of the updated agreement, subject to applicable law.",
    ],
  },
  {
    title: "14. Acceptance of Terms",
    paragraphs: ["By registering, logging in, or accessing Cyber E-Lab, users acknowledge that:"],
    bullets: [
      "They have read and understood this User Agreement.",
      "They agree to follow all platform rules and policies.",
      "They will use the laboratories only for authorized educational purposes.",
      "They understand the consequences of violating the agreement.",
    ],
    callout: 'By selecting "I Agree", you confirm your acceptance of the Cyber E-Lab User Agreement.',
  },
];

/**
 * Mandatory User Agreement & Acceptable Use Policy modal.
 * - mode="gate": blocks platform access until the user explicitly selects "I Agree".
 * - mode="preview": read-only modal from the login screen.
 */
export default function UserAgreementModal({
  mode = "gate",
  user = null,
  onAccept = null,
  onDecline = null,
  onClose = null,
  loading = false,
  error = null,
}) {
  const [checked, setChecked] = useState(false);
  const isGate = mode === "gate";

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="policy-modal-title"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 9999,
        background: "rgba(6, 9, 14, 0.88)",
        backdropFilter: "blur(8px)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "20px",
        fontFamily: sans,
      }}
    >
      <div
        style={{
          width: "100%",
          maxWidth: 780,
          maxHeight: "90vh",
          background: C.panel,
          border: `1px solid ${C.borderLight}`,
          borderRadius: 14,
          boxShadow: "0 24px 64px rgba(0, 0, 0, 0.65)",
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
          color: C.hi,
        }}
      >
        {/* Header */}
        <div
          style={{
            padding: "18px 24px",
            background: C.panel2,
            borderBottom: `1px solid ${C.border}`,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 16,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <div
              style={{
                width: 40,
                height: 40,
                borderRadius: 10,
                background: "rgba(245, 166, 35, 0.14)",
                border: "1px solid rgba(245, 166, 35, 0.35)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                flexShrink: 0,
              }}
            >
              <ShieldCheck size={20} color={C.amber} />
            </div>
            <div>
              <div
                style={{
                  fontFamily: mono,
                  fontSize: 11,
                  letterSpacing: "0.08em",
                  color: C.amber,
                  textTransform: "uppercase",
                  fontWeight: 600,
                }}
              >
                CYBER E-LAB • MANDATORY POLICY
              </div>
              <h2
                id="policy-modal-title"
                style={{ margin: "2px 0 0", fontSize: 18, fontWeight: 700, color: C.hi }}
              >
                User Agreement &amp; Acceptable Use Policy
              </h2>
            </div>
          </div>

          {!isGate && onClose && (
            <button
              type="button"
              onClick={onClose}
              aria-label="Close User Agreement"
              style={{
                background: "transparent",
                border: `1px solid ${C.border}`,
                color: C.mid,
                borderRadius: 8,
                width: 34,
                height: 34,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                cursor: "pointer",
              }}
            >
              <X size={16} />
            </button>
          )}
        </div>

        {/* Metadata strip */}
        <div
          style={{
            padding: "10px 24px",
            background: "rgba(63, 216, 200, 0.06)",
            borderBottom: `1px solid ${C.border}`,
            display: "flex",
            flexWrap: "wrap",
            gap: "12px 24px",
            fontSize: 12,
            fontFamily: mono,
            color: C.mid,
          }}
        >
          <span>
            <strong style={{ color: C.hi }}>Effective Date:</strong> 05 December 2026
          </span>
          <span>
            <strong style={{ color: C.hi }}>Platform:</strong> Cyber E-Lab
          </span>
          <span>
            <strong style={{ color: C.hi }}>Website:</strong> https://decodexe.com
          </span>
          {user?.username && (
            <span style={{ marginLeft: "auto", color: C.cyan }}>
              Account: @{user.username}
            </span>
          )}
        </div>

        {/* Scrollable policy body */}
        <div
          style={{
            padding: "20px 24px",
            overflowY: "auto",
            flex: 1,
            fontSize: 13.5,
            lineHeight: 1.65,
            color: C.mid,
          }}
        >
          {POLICY_SECTIONS.map((sec) => (
            <section key={sec.title} style={{ marginBottom: 20 }}>
              <h3
                style={{
                  margin: "0 0 8px",
                  fontSize: 14.5,
                  fontWeight: 700,
                  color: C.hi,
                  display: "flex",
                  alignItems: "center",
                  gap: 8,
                }}
              >
                <FileText size={14} color={C.amber} />
                {sec.title}
              </h3>

              {sec.paragraphs?.map((p, idx) => (
                <p key={idx} style={{ margin: "0 0 8px" }}>
                  {p}
                </p>
              ))}

              {sec.bullets && (
                <ul style={{ margin: "6px 0 8px", paddingLeft: 20 }}>
                  {sec.bullets.map((b, idx) => (
                    <li key={idx} style={{ marginBottom: 4 }}>
                      {b}
                    </li>
                  ))}
                </ul>
              )}

              {sec.numbered && (
                <ol style={{ margin: "6px 0 8px", paddingLeft: 20 }}>
                  {sec.numbered.map((n, idx) => (
                    <li key={idx} style={{ marginBottom: 4 }}>
                      {n}
                    </li>
                  ))}
                </ol>
              )}

              {sec.callout && (
                <div
                  style={{
                    marginTop: 8,
                    padding: "10px 14px",
                    borderRadius: 8,
                    background: "rgba(245, 166, 35, 0.1)",
                    border: "1px solid rgba(245, 166, 35, 0.35)",
                    color: "#fde68a",
                    fontSize: 13,
                    fontWeight: 600,
                  }}
                >
                  {sec.callout}
                </div>
              )}

              {sec.footer && (
                <p style={{ margin: "6px 0 0", color: C.hi, fontWeight: 500 }}>{sec.footer}</p>
              )}
            </section>
          ))}

          <div
            style={{
              marginTop: 12,
              paddingTop: 14,
              borderTop: `1px solid ${C.border}`,
              fontSize: 12.5,
              color: C.low,
            }}
          >
            <strong style={{ color: C.hi }}>Cyber E-Lab</strong> — Cybersecurity Education &amp; Practical Learning
            Platform • https://decodexe.com
          </div>
        </div>

        {/* Footer / Acceptance gate */}
        <div
          style={{
            padding: "16px 24px",
            background: C.panel2,
            borderTop: `1px solid ${C.border}`,
          }}
        >
          {error && (
            <div
              role="alert"
              style={{
                marginBottom: 12,
                padding: "10px 12px",
                borderRadius: 8,
                background: "rgba(229, 83, 75, 0.12)",
                border: "1px solid rgba(229, 83, 75, 0.4)",
                color: "#fca5a5",
                fontSize: 12.5,
                display: "flex",
                alignItems: "center",
                gap: 8,
              }}
            >
              <AlertCircle size={15} />
              <span>{error}</span>
            </div>
          )}

          {isGate ? (
            <>
              <label
                style={{
                  display: "flex",
                  alignItems: "flex-start",
                  gap: 10,
                  cursor: loading ? "not-allowed" : "pointer",
                  fontSize: 13,
                  color: C.hi,
                  marginBottom: 14,
                  userSelect: "none",
                }}
              >
                <input
                  type="checkbox"
                  checked={checked}
                  disabled={loading}
                  onChange={(e) => setChecked(e.target.checked)}
                  style={{
                    marginTop: 3,
                    width: 16,
                    height: 16,
                    accentColor: C.amber,
                    cursor: loading ? "not-allowed" : "pointer",
                  }}
                />
                <span>
                  I have read and understood the <strong>Cyber E-Lab User Agreement &amp; Acceptable Use Policy</strong>{" "}
                  and agree to use the platform strictly for authorized educational purposes.
                </span>
              </label>

              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
                <button
                  type="button"
                  onClick={onDecline}
                  disabled={loading}
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: 7,
                    padding: "10px 16px",
                    borderRadius: 8,
                    background: "transparent",
                    border: `1px solid ${C.borderLight}`,
                    color: C.mid,
                    fontSize: 13,
                    fontWeight: 600,
                    cursor: loading ? "not-allowed" : "pointer",
                  }}
                >
                  <LogOut size={14} />
                  Decline &amp; Sign Out
                </button>

                <button
                  type="button"
                  onClick={onAccept}
                  disabled={!checked || loading}
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: 8,
                    padding: "10px 22px",
                    borderRadius: 8,
                    border: "none",
                    background: !checked || loading ? "rgba(245, 166, 35, 0.35)" : C.amber,
                    color: !checked || loading ? C.mid : "#0A0D12",
                    fontSize: 13.5,
                    fontWeight: 700,
                    cursor: !checked || loading ? "not-allowed" : "pointer",
                  }}
                >
                  {loading ? (
                    <>
                      <Loader2 size={15} className="smart-spin" />
                      Recording Acceptance...
                    </>
                  ) : (
                    <>
                      <CheckCircle2 size={16} />
                      I Agree
                    </>
                  )}
                </button>
              </div>
            </>
          ) : (
            <div style={{ display: "flex", justifyContent: "flex-end" }}>
              <button
                type="button"
                onClick={onClose}
                style={{
                  padding: "9px 20px",
                  borderRadius: 8,
                  border: "none",
                  background: C.amber,
                  color: "#0A0D12",
                  fontSize: 13,
                  fontWeight: 700,
                  cursor: "pointer",
                }}
              >
                Close
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
