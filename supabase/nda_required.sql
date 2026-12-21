-- Philip (Dec 21): beta testers MUST sign the NDA. The database refuses beta NDA and
-- beta request rows that don't carry a real signature matching the name and both agree boxes.
-- NOT VALID: older rows (from before the signature was required) are left alone.
alter table public.submissions drop constraint if exists submissions_nda_required;
alter table public.submissions add constraint submissions_nda_required check (
  kind not in ('Torch beta NDA signed','Torch beta access request')
  or (
    length(regexp_replace(lower(coalesce(data->>'signature','')),'[^a-z]','','g')) >= 4
    and regexp_replace(lower(coalesce(data->>'signature','')),'[^a-z]','','g')
      = regexp_replace(lower(coalesce(data->>'name','')),'[^a-z]','','g')
    and (kind <> 'Torch beta NDA signed' or (data->>'agree_nda' = 'true' and data->>'agree_age' = 'true' and coalesce(data->>'signed_at','') <> ''))
    and (kind <> 'Torch beta access request' or coalesce(data->>'agreed_nda_and_feedback','') <> '')
  )
) not valid;
