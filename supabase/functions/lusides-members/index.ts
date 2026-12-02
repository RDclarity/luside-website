import { createClient } from "npm:@supabase/supabase-js@2";
import { handlePreflight, json } from "../_shared/cors.ts";
import { allow, clientIp } from "../_shared/ratelimit.ts";

// Wissensarchiv / Members-Bereich
//   { action: "join", email, name?, consent: true, slug?, lang, return_url }
//       → legt Mitglied an (bzw. erneuert den Zugang), schickt den Freischalt-Link per E-Mail,
//         meldet neue Mitglieder ans Team.
//   { action: "content", token, slug, lang } → Premium-Inhalt des Artikels (nur mit gültigem Token)
//   { action: "check", token }               → { ok, email } wenn der Zugang gültig ist
// Secrets: RESEND_API_KEY, optional MAIL_FROM_INFO, MAIL_NOTIFY.

const SUPABASE_URL = Deno.env.get("SUPABASE_URL")!;
const SERVICE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const RESEND_API_KEY = Deno.env.get("RESEND_API_KEY") ?? "";
const MAIL_FROM = Deno.env.get("MAIL_FROM_INFO") ?? "Lusides <inquiry@lusides.com>";
const NOTIFY_TO = [...new Set([...(Deno.env.get("MAIL_NOTIFY") ?? "inquiry@lusides.com").split(","), "rd@rimaequity.com", "mk@rimaequity.com"]
  .map((x) => x.trim().toLowerCase()).filter(Boolean))];
const SITE = "https://lusides.com";

const admin = createClient(SUPABASE_URL, SERVICE_KEY, { auth: { persistSession: false } });
type Row = Record<string, any>;
const esc = (v: unknown) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]!));
const clean = (v: unknown, max: number) => String(v ?? "").replace(/[\u0000-\u001f\u007f]/g, " ").trim().slice(0, max);

async function sha256(s: string) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
function newToken() {
  const b = new Uint8Array(24); crypto.getRandomValues(b);
  return [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
}
async function send(body: Row) {
  if (!RESEND_API_KEY) throw new Error("RESEND_API_KEY fehlt");
  const r = await fetch("https://api.resend.com/emails", {
    method: "POST", headers: { Authorization: `Bearer ${RESEND_API_KEY}`, "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`Resend ${r.status}: ${await r.text()}`);
}
async function memberByToken(token: unknown) {
  if (typeof token !== "string" || !/^[0-9a-f]{48}$/.test(token)) return null;
  const { data } = await admin.from("members").select("id, email, verified_at").eq("token_hash", await sha256(token)).maybeSingle();
  return data;
}

Deno.serve(async (req) => {
  const pre = handlePreflight(req); if (pre) return pre;
  if (req.method !== "POST") return json({ error: "Method not allowed" }, 405);
  let b: Row; try { b = await req.json(); } catch { return json({ error: "invalid JSON" }, 400); }
  const en = b.lang === "en";

  try {
    if (b.action === "join") {
      const email = clean(b.email, 254).toLowerCase();
      const name = clean(b.name, 120) || null;
      const slug = /^[a-z0-9-]{3,120}$/.test(String(b.slug ?? "")) ? String(b.slug) : null;
      if (b.consent !== true) return json({ error: "consent_required" }, 400);
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) return json({ error: "invalid_email" }, 400);
      if (!(await allow(`members:ip:${clientIp(req)}`, 8)) || !(await allow(`members:mail:${email}`, 4, "1 day"))) return json({ error: "rate_limited" }, 429);

      // Rücksprung nur auf lusides.com
      let back = `${SITE}/wissen/`;
      try { const u = new URL(String(b.return_url ?? "")); if (u.origin === SITE) back = u.origin + u.pathname; } catch { /* Standard */ }

      const token = newToken();
      const { data: existing } = await admin.from("members").select("id").eq("email", email).maybeSingle();
      if (existing) {
        await admin.from("members").update({ token_hash: await sha256(token), ...(name ? { name } : {}) }).eq("id", existing.id);
      } else {
        const { error } = await admin.from("members").insert({ email, name, lang: en ? "en" : "de", source_slug: slug, consent_at: new Date().toISOString(), token_hash: await sha256(token) });
        if (error) throw error;
      }
      const link = `${back}?m=${token}`;
      await send({
        from: MAIL_FROM, to: [email], reply_to: NOTIFY_TO[0],
        subject: en ? "Your access to the Lusides knowledge archive" : "Dein Zugang zum Lusides Wissensarchiv",
        html: en
          ? `<p style="font:15px/1.6 Arial,sans-serif">Hello${name ? " " + esc(name) : ""},</p>
             <p style="font:15px/1.6 Arial,sans-serif">click the button to unlock all checklists, templates and step-by-step plans in the Lusides knowledge archive:</p>
             <p><a href="${esc(link)}" style="display:inline-block;background:#2F6BFF;color:#fff;text-decoration:none;font:600 15px Arial,sans-serif;padding:14px 22px;border-radius:999px">Unlock access</a></p>
             <p style="font:13px/1.6 Arial,sans-serif;color:#56677F">The link works on this device and stays valid. Want to talk right away? <a href="${SITE}/termin.html">Book a 30-minute call</a>.</p>
             <p style="font:15px/1.6 Arial,sans-serif">Kind regards<br>Marko Katalan &amp; Richard Dobrohruschka<br>Lusides</p>`
          : `<p style="font:15px/1.6 Arial,sans-serif">Hallo${name ? " " + esc(name) : ""},</p>
             <p style="font:15px/1.6 Arial,sans-serif">mit einem Klick schaltest du alle Checklisten, Vorlagen und Schritt-für-Schritt-Pläne im Lusides Wissensarchiv frei:</p>
             <p><a href="${esc(link)}" style="display:inline-block;background:#2F6BFF;color:#fff;text-decoration:none;font:600 15px Arial,sans-serif;padding:14px 22px;border-radius:999px">Zugang freischalten</a></p>
             <p style="font:13px/1.6 Arial,sans-serif;color:#56677F">Der Link bleibt gültig. Lieber gleich sprechen? <a href="${SITE}/termin.html">30-Minuten-Erstgespräch buchen</a>.</p>
             <p style="font:15px/1.6 Arial,sans-serif">Beste Grüße<br>Marko Katalan &amp; Richard Dobrohruschka<br>Lusides</p>`,
      });
      if (!existing) {
        try {
          await send({
            from: MAIL_FROM, to: NOTIFY_TO, reply_to: email,
            subject: `Neues Mitglied im Wissensarchiv: ${email}`,
            html: `<p style="font:15px/1.6 Arial,sans-serif"><strong>${esc(name || email)}</strong> (<a href="mailto:${esc(email)}">${esc(email)}</a>) hat sich für das Wissensarchiv angemeldet${slug ? ` – über den Artikel <a href="${SITE}/wissen/${esc(slug)}.html">${esc(slug)}</a>` : ""}.</p>
                   <p style="font:13px/1.6 Arial,sans-serif;color:#56677F">Alle Mitglieder im Admin unter „Mitglieder“.</p>`,
          });
        } catch (e) { console.error("notify failed", e); }
      }
      return json({ ok: true });
    }

    if (b.action === "content" || b.action === "check") {
      if (!(await allow(`members:read:${clientIp(req)}`, 300))) return json({ error: "rate_limited" }, 429);
      const m = await memberByToken(b.token);
      if (!m) return json({ error: "invalid_token" }, 401);
      await admin.from("members").update({ last_seen: new Date().toISOString(), ...(m.verified_at ? {} : { verified_at: new Date().toISOString() }) }).eq("id", m.id);
      if (b.action === "check") return json({ ok: true, email: m.email });
      const slug = String(b.slug ?? "");
      if (!/^[a-z0-9-]{3,120}$/.test(slug)) return json({ error: "not found" }, 404);
      let { data: c } = await admin.from("knowledge_premium").select("title, html").eq("slug", slug).eq("lang", en ? "en" : "de").maybeSingle();
      if (!c && en) ({ data: c } = await admin.from("knowledge_premium").select("title, html").eq("slug", slug).eq("lang", "de").maybeSingle());
      if (!c) return json({ error: "not found" }, 404);
      return json({ ok: true, title: c.title, html: c.html, email: m.email });
    }

    return json({ error: "unknown action" }, 400);
  } catch (e) {
    console.error(e);
    return json({ error: "server error" }, 500);
  }
});
