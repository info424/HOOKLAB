// <a download> is ignored for cross-origin URLs (Vercel page -> Railway media),
// so the browser would just open the video. Fetch as a blob instead.
// Needs CORS on /media (Daniel's CORSMiddleware covers mounted routes).
// "no-store": the <video> already cached this URL from a non-CORS request; don't reuse that entry.
// Returns false on failure. No window.open fallback: after an await, popup blockers swallow it.
export async function downloadFile(url: string, filename: string): Promise<boolean> {
  try {
    const r = await fetch(url, { cache: "no-store" });
    if (!r.ok) return false;
    const href = URL.createObjectURL(await r.blob());
    const a = Object.assign(document.createElement("a"), { href, download: filename });
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(href), 10_000);
    return true;
  } catch {
    return false;
  }
}

export async function copyText(text: string): Promise<boolean> {
  try { await navigator.clipboard.writeText(text); return true; } catch { return false; }
}
