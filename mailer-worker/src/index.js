const JSON_HEADERS = {
  "Content-Type": "application/json",
  "Cache-Control": "no-store",
};

const VALID_VOTE_ID = /^[a-z0-9][a-z0-9/_-]{0,159}$/;
const VALID_CHOICES = new Set(["", "up", "down"]);

const ALLOWED_ORIGINS = new Set([
  "https://osmoticpoet.com",
  "https://www.osmoticpoet.com",
  "https://osmoticpoet.pages.dev",
]);

const RATE_BUCKETS = new Map();

function isAllowedOrigin(request) {
  const origin = request.headers.get("Origin");
  if (!origin) return false;
  return ALLOWED_ORIGINS.has(origin);
}

function isRateLimited(request, keyPrefix, maxRequests, windowMs) {
  const ip = request.headers.get("CF-Connecting-IP") || "unknown";
  const key = `${keyPrefix}:${ip}`;
  const now = Date.now();
  if (RATE_BUCKETS.size > 2000) {
    for (const [k, v] of RATE_BUCKETS) {
      if (now >= v.resetAt) RATE_BUCKETS.delete(k);
    }
  }
  const entry = RATE_BUCKETS.get(key);
  if (!entry || now >= entry.resetAt) {
    RATE_BUCKETS.set(key, { count: 1, resetAt: now + windowMs });
    return false;
  }
  entry.count += 1;
  return entry.count > maxRequests;
}

function jsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: JSON_HEADERS });
}

async function handleVotes(request, env) {
  if (request.method === "GET") {
    const id = (new URL(request.url).searchParams.get("id") || "").trim();
    if (!VALID_VOTE_ID.test(id)) {
      return jsonResponse({ error: "Invalid id" }, 400);
    }
    const row = await env.VOTES_DB
      .prepare("SELECT up, down FROM votes WHERE id = ?")
      .bind(id)
      .first();
    return jsonResponse({ up: row?.up ?? 0, down: row?.down ?? 0 });
  }

  if (request.method !== "POST") {
    return jsonResponse({ error: "Method not allowed" }, 405);
  }
  if (!isAllowedOrigin(request)) {
    return jsonResponse({ error: "Forbidden origin" }, 403);
  }
  if (isRateLimited(request, "votes", 30, 60_000)) {
    return jsonResponse({ error: "Too many requests" }, 429);
  }

  let payload;
  try {
    payload = await request.json();
  } catch {
    return jsonResponse({ error: "Invalid JSON" }, 400);
  }

  const id = String(payload?.id || "").trim();
  const prev = String(payload?.prev || "");
  const next = String(payload?.next || "");
  if (!VALID_VOTE_ID.test(id) || !VALID_CHOICES.has(prev) || !VALID_CHOICES.has(next)) {
    return jsonResponse({ error: "Invalid vote payload" }, 400);
  }

  const dUp = (next === "up" ? 1 : 0) - (prev === "up" ? 1 : 0);
  const dDown = (next === "down" ? 1 : 0) - (prev === "down" ? 1 : 0);

  if (dUp !== 0 || dDown !== 0) {
    await env.VOTES_DB.prepare(
      `INSERT INTO votes (id, up, down)
       VALUES (?, MAX(0, ?), MAX(0, ?))
       ON CONFLICT(id) DO UPDATE SET
         up = MAX(0, up + ?),
         down = MAX(0, down + ?)`
    )
      .bind(id, dUp, dDown, dUp, dDown)
      .run();
  }

  const row = await env.VOTES_DB
    .prepare("SELECT up, down FROM votes WHERE id = ?")
    .bind(id)
    .first();
  return jsonResponse({ up: row?.up ?? 0, down: row?.down ?? 0 });
}

function escapeHtml(s) {
  return String(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function htmlPage(title, heading, bodyHtml, status = 200) {
  const html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>${escapeHtml(title)} — OsmoticPoet</title>
  <style>
    body { font-family: Georgia, serif; background: #faf8f5; color: #222; margin: 0; padding: 40px 20px; }
    .box { max-width: 520px; margin: 0 auto; background: #fff; border: 1px solid #e5dfd5; border-radius: 12px; padding: 28px; box-shadow: 0 4px 18px rgba(0,0,0,0.04); }
    h1 { margin: 0 0 12px; font-size: 1.4rem; }
    p { line-height: 1.6; color: #444; }
    a.btn { display: inline-block; margin-top: 14px; padding: 10px 18px; background: #2c4a3e; color: #fff; text-decoration: none; border-radius: 8px; font-family: system-ui, sans-serif; font-size: 0.92rem; }
  </style>
</head>
<body>
  <div class="box">
    <h1>${escapeHtml(heading)}</h1>
    ${bodyHtml}
  </div>
</body>
</html>`;
  return new Response(html, {
    status,
    headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" },
  });
}

async function handleNotesList(request, env) {
  if (request.method !== "GET") {
    return jsonResponse({ error: "Method not allowed" }, 405);
  }
  const id = (new URL(request.url).searchParams.get("id") || "").trim();
  if (!VALID_VOTE_ID.test(id)) {
    return jsonResponse({ error: "Invalid id" }, 400);
  }
  const { results } = await env.VOTES_DB
    .prepare(
      `SELECT id, name, message, created_at
       FROM notes
       WHERE piece_id = ? AND status = 'approved'
       ORDER BY created_at DESC, id DESC
       LIMIT 100`
    )
    .bind(id)
    .all();
  return jsonResponse({ notes: results || [] });
}

async function handleNoteModerate(request, env) {
  if (request.method !== "GET") {
    return htmlPage("Method Not Allowed", "Method Not Allowed", "<p>Invalid request method.</p>", 405);
  }
  const url = new URL(request.url);
  const action = url.searchParams.get("action");
  const id = Number.parseInt(url.searchParams.get("id") || "", 10);
  const token = (url.searchParams.get("token") || "").trim();

  if (!Number.isInteger(id) || id <= 0 || !token || (action !== "approve" && action !== "delete")) {
    return htmlPage("Invalid Link", "Invalid moderation link", "<p>This moderation link is incomplete or malformed.</p>", 400);
  }

  const row = await env.VOTES_DB
    .prepare("SELECT id, piece_id, name, message, status, token FROM notes WHERE id = ?")
    .bind(id)
    .first();

  if (!row || row.token !== token) {
    return htmlPage(
      "Note Not Found",
      "Note not found",
      "<p>This note has already been deleted or the link is no longer valid.</p>",
      404
    );
  }

  if (action === "approve") {
    if (row.status !== "approved") {
      await env.VOTES_DB
        .prepare("UPDATE notes SET status = 'approved' WHERE id = ? AND token = ?")
        .bind(id, token)
        .run();
    }
    const pageUrl = `https://osmoticpoet.com/${row.piece_id}`;
    return htmlPage(
      "Note Approved",
      "Reader note approved",
      `<p><strong>${escapeHtml(row.name)}</strong>'s note is now published on your site.</p><p style="white-space: pre-wrap; background: #faf8f5; padding: 12px; border-radius: 8px; border: 1px solid #e5dfd5;">${escapeHtml(row.message)}</p><a class="btn" href="${escapeHtml(pageUrl)}">View Page</a>`
    );
  }

  await env.VOTES_DB
    .prepare("DELETE FROM notes WHERE id = ? AND token = ?")
    .bind(id, token)
    .run();
  return htmlPage(
    "Note Deleted",
    "Reader note deleted",
    `<p>The note from <strong>${escapeHtml(row.name)}</strong> has been permanently removed and will not appear on your site.</p>`
  );
}

async function handleNote(request, env) {
  if (request.method !== "POST") {
    return jsonResponse({ success: false, message: "Method not allowed" }, 405);
  }
  if (!isAllowedOrigin(request)) {
    return jsonResponse({ success: false, message: "Forbidden origin." }, 403);
  }
  if (isRateLimited(request, "note", 5, 600_000)) {
    return jsonResponse({ success: false, message: "Too many notes sent recently. Please wait a few minutes." }, 429);
  }

  const formData = await request.formData();
  if (formData.get("botcheck")) {
    return jsonResponse({ success: true });
  }

  const name = String(formData.get("name") || "").trim().slice(0, 120);
  const email = String(formData.get("email") || "").trim().slice(0, 160);
  const message = String(formData.get("message") || "").trim().slice(0, 4000);
  const pieceId = String(formData.get("piece_id") || "").trim();
  const isPrivate = formData.get("private") === "1" || formData.get("private") === "on";
  const rawSubject = String(formData.get("subject") || "New Note from OsmoticPoet");
  const baseSubject = rawSubject.replace(/[\r\n]+/g, " ").trim().slice(0, 160);
  const subject = isPrivate ? `[Private Note] ${baseSubject}` : baseSubject;

  if (!name || !message) {
    return jsonResponse({ success: false, message: "Please enter both your name and a comment." }, 400);
  }
  if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    return jsonResponse(
      { success: false, message: "Please enter a valid email address or leave it blank." },
      400
    );
  }

  let moderationText = "";
  let moderationHtml = "";

  if (!isPrivate && VALID_VOTE_ID.test(pieceId)) {
    const token = crypto.randomUUID().replace(/-/g, "") + crypto.randomUUID().replace(/-/g, "");
    const insertRes = await env.VOTES_DB
      .prepare(
        `INSERT INTO notes (piece_id, name, message, status, token, created_at)
         VALUES (?, ?, ?, 'pending', ?, ?)`
      )
      .bind(pieceId, name, message, token, Date.now())
      .run();

    const noteId = insertRes.meta?.last_row_id;
    const approveUrl = `https://osmoticpoet.com/api/note/moderate?action=approve&id=${noteId}&token=${token}`;
    const deleteUrl = `https://osmoticpoet.com/api/note/moderate?action=delete&id=${noteId}&token=${token}`;

    moderationText = `\n\n---\nApprove & Publish:\n${approveUrl}\n\nDelete:\n${deleteUrl}`;
    moderationHtml = `
      <hr style="border: 0; border-top: 1px solid #ddd; margin: 20px 0;">
      <p style="margin: 0 0 12px; font-size: 14px; color: #555;">This reader requested to share this note publicly (pending your approval):</p>
      <p style="margin: 0;">
        <a href="${approveUrl}" style="display: inline-block; padding: 10px 18px; background: #2c4a3e; color: #ffffff; text-decoration: none; border-radius: 6px; font-family: system-ui, sans-serif; font-size: 14px; margin-right: 10px;">Approve &amp; Publish</a>
        <a href="${deleteUrl}" style="display: inline-block; padding: 10px 18px; background: #ffffff; color: #b43c2e; border: 1px solid #b43c2e; text-decoration: none; border-radius: 6px; font-family: system-ui, sans-serif; font-size: 14px;">Delete Note</a>
      </p>`;
  } else if (isPrivate) {
    moderationText = "\n\n[Marked private — will not be published on the site.]";
    moderationHtml = `<p style="margin: 16px 0 0; font-size: 13px; color: #666;"><em>Marked private — will not be published on the site.</em></p>`;
  }

  const payload = {
    to: "mgsnell201@gmail.com",
    from: "OsmoticPoet Notes <notes@osmoticpoet.com>",
    subject,
    text: `Name: ${name}\nEmail: ${email || "(not provided)"}\n\nMessage:\n${message}${moderationText}`,
    html: `<div style="font-family: Georgia, serif; max-width: 600px; line-height: 1.6; color: #222;"><h2 style="margin: 0 0 12px;">${escapeHtml(subject)}</h2><p><strong>Name:</strong> ${escapeHtml(name)}<br><strong>Email:</strong> ${escapeHtml(email || "(not provided)")}</p><hr style="border: 0; border-top: 1px solid #ddd; margin: 16px 0;"><p style="white-space: pre-wrap;">${escapeHtml(message)}</p>${moderationHtml}</div>`,
  };
  if (email) payload.replyTo = email;

  await env.EMAIL.send(payload);
  return jsonResponse({ success: true, private: isPrivate });
}

export default {
  async fetch(request, env) {
    try {
      const { pathname } = new URL(request.url);
      if (pathname === "/api/votes") {
        return await handleVotes(request, env);
      }
      if (pathname === "/api/notes") {
        return await handleNotesList(request, env);
      }
      if (pathname === "/api/note/moderate") {
        return await handleNoteModerate(request, env);
      }
      return await handleNote(request, env);
    } catch {
      return jsonResponse(
        { success: false, message: "Could not complete request right now." },
        500
      );
    }
  },
};
