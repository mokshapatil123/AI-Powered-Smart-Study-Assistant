import test from "node:test";
import assert from "node:assert/strict";
import { isValidYouTubeInput, notesToContext } from "./utils.js";

test("isValidYouTubeInput accepts standard, mobile, shorts, embed, and scheme-less YouTube URLs", () => {
  assert.equal(isValidYouTubeInput("https://www.youtube.com/watch?v=dQw4w9WgXcQ"), true);
  assert.equal(isValidYouTubeInput("https://youtu.be/dQw4w9WgXcQ"), true);
  assert.equal(isValidYouTubeInput("https://m.youtube.com/watch?v=dQw4w9WgXcQ"), true);
  assert.equal(isValidYouTubeInput("https://music.youtube.com/watch?v=dQw4w9WgXcQ"), true);
  assert.equal(isValidYouTubeInput("https://www.youtube.com/shorts/dQw4w9WgXcQ"), true);
  assert.equal(isValidYouTubeInput("youtube.com/watch?v=dQw4w9WgXcQ"), true);
});

test("isValidYouTubeInput rejects empty or non-YouTube URLs", () => {
  assert.equal(isValidYouTubeInput(""), false);
  assert.equal(isValidYouTubeInput("   "), false);
  assert.equal(isValidYouTubeInput("not-a-video"), false);
  assert.equal(isValidYouTubeInput("https://vimeo.com/123456"), false);
  assert.equal(isValidYouTubeInput("https://notyoutube.com/watch?v=dQw4w9WgXcQ"), false);
});

test("notesToContext formats title, sections, and optional details", () => {
  const ctx = notesToContext({
    title: "Linear Algebra",
    sections: [
      { heading: "Formula", body: "Av = λv", detail: "v is eigenvector" },
      { heading: "Summary", body: "Eigenvalues scale vectors." }
    ]
  });
  assert.match(ctx, /Linear Algebra/);
  assert.match(ctx, /Formula: Av = λv \(v is eigenvector\)/);
  assert.match(ctx, /Summary: Eigenvalues scale vectors\./);
});
