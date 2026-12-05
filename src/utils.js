export function isValidYouTubeInput(raw) {
  const value = String(raw ?? "").trim();
  if (!value) return false;
  const candidate = /^[a-zA-Z][a-zA-Z0-9+.-]*:\/\//.test(value) ? value : `https://${value}`;
  try {
    const parsed = new URL(candidate);
    const host = parsed.hostname.toLowerCase();
    return [
      "youtube.com",
      "www.youtube.com",
      "m.youtube.com",
      "music.youtube.com",
      "youtube-nocookie.com",
      "www.youtube-nocookie.com",
      "youtu.be",
      "www.youtu.be"
    ].includes(host);
  } catch {
    return false;
  }
}

export function notesToContext(notesObj) {
  if (!notesObj) return "";
  const sections = (notesObj.sections || [])
    .map(s => `${s.heading}: ${s.body}${s.detail ? ` (${s.detail})` : ""}`)
    .join("\n");
  return `${notesObj.title || "Study Notes"}\n${sections}`.trim();
}
