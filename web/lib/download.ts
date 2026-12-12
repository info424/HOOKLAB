// <a download> is ignored for cross-origin URLs (Vercel page -> Railway media),
// so the browser would just open the video. Fetch as a blob instead.
// Needs CORS on /media (Daniel's CORSMiddleware covers mounted routes).
export async function downloadFile(url: string, filename: string) {
  try {
    const r = await fetch(url);
    if (!r.ok) throw new Error(String(r.status));
    const href = URL.createObjectURL(await r.blob());
    const a = Object.assign(document.createElement("a"), { href, download: filename });
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(href), 10_000);
  } catch {
    window.open(url, "_blank", "noopener"); // fallback: at least show the video
  }
}

export async function copyText(text: string): Promise<boolean> {
  try { await navigator.clipboard.writeText(text); return true; } catch { return false; }
}
