/**
 * Save a Blob as a file in the browser.
 *
 * The link is attached to the page while it is clicked, and the object URL is kept for
 * a minute afterwards: Firefox ignores clicks on links that are not in the document, and
 * revoking the URL straight after the click can cancel the download in Firefox and Safari.
 */
export function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.style.display = "none";
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
