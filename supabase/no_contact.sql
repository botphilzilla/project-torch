-- TORCH: testimonies can't contain links, emails or phone numbers (Philip, Dec 20 2026).
-- Enforced by the database, so it can't be skipped by going around the site. Safe to run again.
-- NOT VALID: older rows aren't re-checked; every new or edited testimony is.
create or replace function public.torch_no_contact(t text) returns boolean
language sql immutable as $$
  select not (
       t ~* '(https?://|www\.)'
    or t ~* '\m[a-z0-9-]+(\.|\s*\(dot\)\s*|\s*\[dot\]\s*| dot )(com|net|org|io|co|me|ly|gg|tv|app|link|info|biz|us|uk|ca|xyz|site|online|church|music|shop|store|live|page|to|be)\M'
    or t ~* '[a-z0-9._%+-]+\s*(@|\(at\)|\[at\])\s*[a-z0-9-]+\s*(\.|\(dot\)| dot )\s*[a-z]{2,}'
    or t ~  '\d{10,}'
    or t ~  '(\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}'
    or t ~  '\+\d[\d\s().-]{7,}\d'
  )
$$;
alter table public.testimonies drop constraint if exists testimonies_no_contact;
alter table public.testimonies add constraint testimonies_no_contact check (public.torch_no_contact(body)) not valid;
