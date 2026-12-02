-- Wissensarchiv: Mitglieder (Freischaltung per E-Mail-Link) und Premium-Inhalte.
-- Nach 20261013110000_folder_email.sql ausführen. Idempotent.
-- Premium-Inhalte liegen NUR hier in der Datenbank (das GitHub-Repo ist öffentlich).
-- Zugriff ausschließlich über die Edge Function lusides-members (Service-Role); Admins lesen.

create table if not exists public.members (
  id           uuid primary key default gen_random_uuid(),
  created_at   timestamptz not null default now(),
  email        text not null unique check (char_length(email) <= 254 and email ~ '^[^\s@]+@[^\s@]+\.[^\s@]{2,}$'),
  name         text check (name is null or char_length(name) <= 120),
  company      text check (company is null or char_length(company) <= 160),
  lang         text not null default 'de' check (lang in ('de', 'en')),
  source_slug  text check (source_slug is null or char_length(source_slug) <= 120),
  consent_at   timestamptz not null,
  token_hash   text,                         -- sha256 des Zugangs-Tokens (der Token selbst steht nur im Link)
  verified_at  timestamptz,                  -- erster Klick auf den Link
  last_seen    timestamptz,
  status       text not null default 'neu' check (status in ('neu', 'kontaktiert'))
);
create index if not exists members_created_idx on public.members (created_at desc);
create index if not exists members_token_idx on public.members (token_hash);

create table if not exists public.knowledge_premium (
  slug        text not null check (slug ~ '^[a-z0-9-]{3,120}$'),
  lang        text not null default 'de' check (lang in ('de', 'en')),
  title       text not null,
  html        text not null,
  updated_at  timestamptz not null default now(),
  primary key (slug, lang)
);

alter table public.members enable row level security;
alter table public.knowledge_premium enable row level security;
revoke all on public.members from anon;
revoke all on public.knowledge_premium from anon, authenticated;
grant select, update on public.members to authenticated;
drop policy if exists "admins read members" on public.members;
drop policy if exists "admins update members" on public.members;
create policy "admins read members" on public.members for select to authenticated using (public.is_admin());
create policy "admins update members" on public.members for update to authenticated using (public.is_admin()) with check (public.is_admin());
