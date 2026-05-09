-- Renovation Agent — schema
--
-- Designed for Postgres / Supabase. The MVP runs on SQLite using a subset
-- of these tables; src/storage.py handles both. In Postgres, run this file
-- as-is. In SQLite, the storage layer will create the same tables minus
-- pg-specific types (uuid -> text, jsonb -> text, etc).

-- =====================================================================
-- 1. content_ideas — output of the research agent
-- =====================================================================
create table if not exists content_ideas (
    id              uuid primary key default gen_random_uuid(),
    created_at      timestamptz not null default now(),
    pillar          text not null,             -- cost_reality | red_flags | scope_education | bid_comparison | landlord_turnover | permits_code
    topic           text not null,
    hook            text not null,             -- the 1-2 line opener
    angle           text,                      -- why this hook works
    sources         jsonb not null default '[]'::jsonb,  -- [{type, url, note}]
    trend_score     numeric(4,2),              -- 0.00–10.00, set by research agent
    novelty_score   numeric(4,2),              -- 0.00–10.00, set by strategy agent
    status          text not null default 'new'  -- new | selected | rejected | archived
        check (status in ('new', 'selected', 'rejected', 'archived')),
    notes           text
);

create index if not exists idx_content_ideas_status on content_ideas(status, created_at desc);
create index if not exists idx_content_ideas_pillar on content_ideas(pillar);

-- =====================================================================
-- 2. content_drafts — output of the writing agent
-- =====================================================================
create table if not exists content_drafts (
    id              uuid primary key default gen_random_uuid(),
    idea_id         uuid references content_ideas(id) on delete set null,
    created_at      timestamptz not null default now(),
    platform        text not null              -- x | tiktok | youtube_shorts | instagram | linkedin | newsletter
        check (platform in ('x', 'tiktok', 'youtube_shorts', 'instagram', 'linkedin', 'newsletter')),
    format          text not null              -- post | thread | short_script | reel | carousel | email
        check (format in ('post', 'thread', 'short_script', 'reel', 'carousel', 'email')),
    body            text not null,             -- final copy
    body_meta       jsonb not null default '{}'::jsonb,  -- {chars, lines, hashtags, has_cta, ...}
    cta             text,
    visual_brief_id uuid references visual_briefs(id) on delete set null,
    status          text not null default 'draft' -- draft | approved | scheduled | posted | rejected
        check (status in ('draft', 'approved', 'scheduled', 'posted', 'rejected')),
    approved_by     text,
    approved_at     timestamptz,
    scheduled_for   timestamptz,
    posted_at       timestamptz,
    external_post_id text,                     -- id from Buffer/Publer/native API
    external_url    text                       -- canonical URL of the post once live
);

create index if not exists idx_drafts_status on content_drafts(status, created_at desc);
create index if not exists idx_drafts_platform on content_drafts(platform, status);

-- =====================================================================
-- 3. visual_briefs — output of the visual agent
-- =====================================================================
create table if not exists visual_briefs (
    id              uuid primary key default gen_random_uuid(),
    created_at      timestamptz not null default now(),
    kind            text not null              -- sora | runway | pika | image | canva_carousel | thumbnail | capcut
        check (kind in ('sora', 'runway', 'pika', 'image', 'canva_carousel', 'thumbnail', 'capcut')),
    prompt          text not null,
    notes           text,
    asset_url       text                       -- filled in once asset is rendered/uploaded
);

-- =====================================================================
-- 4. analytics_snapshots — periodic pull from each platform
-- =====================================================================
create table if not exists analytics_snapshots (
    id              uuid primary key default gen_random_uuid(),
    draft_id        uuid not null references content_drafts(id) on delete cascade,
    captured_at     timestamptz not null default now(),
    impressions     bigint default 0,
    likes           bigint default 0,
    comments        bigint default 0,
    shares          bigint default 0,
    saves           bigint default 0,
    profile_visits  bigint default 0,
    follows         bigint default 0,
    link_clicks     bigint default 0,
    raw             jsonb                      -- raw API blob for debugging
);

create index if not exists idx_snapshots_draft on analytics_snapshots(draft_id, captured_at desc);

-- =====================================================================
-- 5. subscribers — email list (lead magnet captures)
-- =====================================================================
create table if not exists subscribers (
    id              uuid primary key default gen_random_uuid(),
    email           citext not null unique,
    created_at      timestamptz not null default now(),
    source          text,                      -- landing_page | x_thread | tiktok_bio | other
    project_type    text,                      -- bath | kitchen | full_gut | turnover | other
    zip             text,
    consent_at      timestamptz not null default now(),
    unsubscribed_at timestamptz,
    tags            text[] default '{}'
);

-- =====================================================================
-- 6. products — digital products
-- =====================================================================
create table if not exists products (
    id              uuid primary key default gen_random_uuid(),
    sku             text unique not null,
    name            text not null,
    price_cents     integer not null,
    description     text,
    delivery_url    text,                      -- gumroad / stripe payment link
    active          boolean not null default true
);

-- =====================================================================
-- 7. orders — product purchases
-- =====================================================================
create table if not exists orders (
    id              uuid primary key default gen_random_uuid(),
    created_at      timestamptz not null default now(),
    subscriber_id   uuid references subscribers(id) on delete set null,
    product_id      uuid not null references products(id),
    amount_cents    integer not null,
    currency        text not null default 'USD',
    provider        text not null,             -- stripe | gumroad | manual
    provider_ref    text,                      -- stripe charge id, gumroad sale id
    status          text not null default 'paid'
        check (status in ('pending', 'paid', 'refunded', 'disputed'))
);

-- =====================================================================
-- 8. bid_reviews — paid bid review intake + delivery
-- =====================================================================
create table if not exists bid_reviews (
    id              uuid primary key default gen_random_uuid(),
    created_at      timestamptz not null default now(),
    subscriber_id   uuid references subscribers(id) on delete set null,
    order_id        uuid references orders(id) on delete set null,
    project_type    text not null,
    location        text not null,             -- borough / city / state
    estimate_files  jsonb not null default '[]'::jsonb,  -- [{name, url}]
    customer_notes  text,
    draft_review    text,                      -- agent-drafted review
    final_review    text,                      -- after human approval
    status          text not null default 'intake'
        check (status in ('intake', 'drafted', 'approved', 'sent', 'refunded')),
    approved_by     text,
    approved_at     timestamptz,
    sent_at         timestamptz
);

-- =====================================================================
-- 9. leads — qualified construction leads, routed to vetted partner GCs by region (config/partners.yaml)
-- =====================================================================
create table if not exists leads (
    id              uuid primary key default gen_random_uuid(),
    created_at      timestamptz not null default now(),
    subscriber_id   uuid references subscribers(id) on delete set null,
    name            text,
    phone           text,
    email           text,
    location        text,
    project_type    text,
    budget_low_cents bigint,
    budget_high_cents bigint,
    timeline        text,
    photos          jsonb not null default '[]'::jsonb,
    qualification   text not null default 'cold'  -- cold | warm | hot
        check (qualification in ('cold', 'warm', 'hot')),
    routed_to_partner_at timestamptz,
    partner_id      text,                      -- key from config/partners.yaml
    notes           text
);

-- =====================================================================
-- 10. agent_runs — observability for every pipeline run
-- =====================================================================
create table if not exists agent_runs (
    id              uuid primary key default gen_random_uuid(),
    started_at      timestamptz not null default now(),
    finished_at     timestamptz,
    agent           text not null,             -- research | strategy | writing | visual | analytics | funnel | sales
    input_meta      jsonb,
    output_meta     jsonb,
    tokens_in       integer,
    tokens_out      integer,
    cost_cents      integer,
    error           text,
    status          text not null default 'running'
        check (status in ('running', 'success', 'error'))
);

create index if not exists idx_agent_runs_agent on agent_runs(agent, started_at desc);
