-- Run this once in the Supabase SQL editor (Dashboard -> SQL Editor -> New query)
create extension if not exists "pgcrypto";

create table if not exists public.subjects (
  id          uuid primary key default gen_random_uuid(),
  name        text not null,
  description text default '',
  color       text default '#6366f1',
  created_at  timestamptz not null default now()
);

create table if not exists public.lectures (
  id               uuid primary key default gen_random_uuid(),
  subject_id       uuid references public.subjects(id) on delete cascade,
  title            text not null default 'Untitled',
  ppt_text         text default '',
  pyq_text         text default '',
  summaries        jsonb not null default '[]'::jsonb,
  notes            text default '',
  duration_seconds integer default 0,
  created_at       timestamptz not null default now()
);

create index if not exists lectures_subject_id_idx on public.lectures(subject_id);

-- If you use the anon key (not the service_role key) the backend needs access.
-- Simplest for local/dev use: disable RLS on these two tables.
alter table public.subjects disable row level security;
alter table public.lectures disable row level security;

-- ── Retrieval (RAG) over lecture slides and previous-year questions ──
-- Each slide and each PYQ question is stored as one chunk with a 384-dim
-- embedding from sentence-transformers/all-MiniLM-L6-v2 (L2-normalised).
create extension if not exists vector;

create table if not exists public.lecture_chunks (
  id          uuid primary key default gen_random_uuid(),
  lecture_id  uuid not null references public.lectures(id) on delete cascade,
  subject_id  uuid references public.subjects(id) on delete cascade,
  source      text not null check (source in ('slide', 'pyq')),
  position    integer not null,
  content     text not null,
  embedding   vector(384) not null,
  created_at  timestamptz not null default now()
);

create index if not exists lecture_chunks_lecture_idx on public.lecture_chunks(lecture_id, source);
alter table public.lecture_chunks disable row level security;

-- Multi-query retrieval: score every chunk of one lecture and source against
-- each query embedding, keep each chunk's best cosine similarity, return top k.
-- query_embeddings is a JSON array of 384-number arrays.
create or replace function public.match_lecture_chunks(
  query_embeddings jsonb,
  p_lecture_id     uuid,
  p_source         text,
  match_count      int default 5
)
returns table (id uuid, source text, "position" int, content text, similarity float)
language sql stable
as $$
  with q as (
    select (value::text)::vector(384) as emb
    from jsonb_array_elements(query_embeddings)
  )
  select c.id, c.source, c.position, c.content,
         max(1 - (c.embedding <=> q.emb)) as similarity
  from public.lecture_chunks c
  cross join q
  where c.lecture_id = p_lecture_id and c.source = p_source
  group by c.id, c.source, c.position, c.content
  order by similarity desc
  limit match_count;
$$;
