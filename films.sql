\.
analyze wanted;
set local enable_hashjoin=off;
set local enable_mergejoin=off;
select json_build_object('key',w.title,'title',f.title,'tmdb',f.tmdb,'imdb',f.details->>'imdb_id',
 'date',f.details->>'release_date','composers',array(select x->>'name' from jsonb_array_elements(f.credits->'crew') x where x->>'job'='Original Music Composer'))
from wanted w cross join lateral (
 select title,tmdb,details,credits from public.films where active and details is not null and lower(title)=w.title offset 0
) f;
rollback;
