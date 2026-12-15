import type { Finding } from "../services/api";

export interface ReportPayload {
  id: number;
  patientName: string;
  xrayType: string;
  createdAt: string;
  status: string;
  findings: Finding[];
  notes?: string | null;
  imageDataUrl?: string | null;
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export async function blobUrlToDataUrl(blobUrl: string): Promise<string | null> {
  try {
    const res = await fetch(blobUrl);
    const blob = await res.blob();
    return await new Promise((resolve) => {
      const reader = new FileReader();
      reader.onloadend = () => resolve(typeof reader.result === "string" ? reader.result : null);
      reader.readAsDataURL(blob);
    });
  } catch {
    return null;
  }
}

export function downloadMedicalReport(report: ReportPayload): void {
  const rows =
    report.findings.length > 0
      ? report.findings
          .map(
            (f, i) => `
        <tr>
          <td>${i + 1}</td>
          <td><strong>${escapeHtml(f.name)}</strong></td>
          <td>${escapeHtml(f.status)}</td>
          <td>${f.confidence.toFixed(1)}%</td>
          <td>${escapeHtml(f.description || "-")}</td>
        </tr>`
          )
          .join("")
      : `<tr><td colspan="5">No findings recorded.</td></tr>`;

  const imgBlock = report.imageDataUrl
    ? `<div class="img-box"><img src="${report.imageDataUrl}" alt="Dental X-ray" /></div>`
    : "";

  const notesBlock = report.notes
    ? `<div class="notes"><h3>Doctor's Clinical Notes</h3><p>${escapeHtml(report.notes)}</p></div>`
    : "";

  const html = `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>DENTORA Medical Report #${report.id}</title>
<style>
  body { font-family: Arial, sans-serif; color: #173b53; max-width: 900px; margin: 30px auto; padding: 0 20px; }
  header { display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid #168b87; padding-bottom: 14px; margin-bottom: 20px; }
  h1 { margin: 0; color: #173b53; font-size: 24px; }
  .meta { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; background: #f4f9fb; padding: 14px; border-radius: 8px; margin-bottom: 20px; }
  .meta span { display: block; font-size: 12px; color: #64748b; }
  .meta strong { font-size: 15px; }
  .img-box { text-align: center; margin-bottom: 22px; background: #0f172a; padding: 12px; border-radius: 8px; }
  .img-box img { max-width: 100%; max-height: 440px; object-fit: contain; }
  table { width: 100%; border-collapse: collapse; margin-bottom: 20px; }
  th { background: #173b53; color: white; text-align: left; padding: 10px; font-size: 13px; }
  td { border-bottom: 1px solid #e2e8f0; padding: 10px; font-size: 13px; }
  .notes { background: #f8fafc; border-left: 4px solid #168b87; padding: 12px 16px; border-radius: 6px; margin-bottom: 20px; }
  .disclaimer { background: #fff7e8; color: #94651e; padding: 12px; border-radius: 6px; font-size: 13px; }
</style>
</head>
<body>
  <header>
    <div><h1>DENTORA — AI Dental X-ray Report</h1></div>
    <div>Report #${report.id}</div>
  </header>
  <section class="meta">
    <div><span>Patient</span><strong>${escapeHtml(report.patientName)}</strong></div>
    <div><span>X-ray Type</span><strong>${escapeHtml(report.xrayType)}</strong></div>
    <div><span>Status</span><strong>${escapeHtml(report.status)}</strong></div>
    <div><span>Date</span><strong>${new Date(report.createdAt).toLocaleDateString()}</strong></div>
  </section>
  ${imgBlock}
  <table>
    <thead><tr><th>#</th><th>Finding</th><th>Status</th><th>Confidence</th><th>Details</th></tr></thead>
    <tbody>${rows}</tbody>
  </table>
  ${notesBlock}
  <div class="disclaimer">
    AI-assisted decision-support output only. All findings must be reviewed and confirmed by a qualified dental professional.
  </div>
</body>
</html>`;

  const blob = new Blob([html], { type: "text/html;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `dentora-report-${report.id}.html`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
