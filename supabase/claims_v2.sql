-- Torch: ask for more details on profile claims (phone, mailing address, official social link, company).
-- Paste into Supabase > SQL Editor > New query, then press Run. Safe to run again.
alter table public.claims add column if not exists phone   text check (phone   is null or length(phone)   between 7 and 40);
alter table public.claims add column if not exists address text check (address is null or length(address) between 5 and 300);
alter table public.claims add column if not exists social  text check (social  is null or (social ~ '^https://' and length(social) <= 300));
alter table public.claims add column if not exists company text check (company is null or length(company) <= 200);
notify pgrst, 'reload schema';
