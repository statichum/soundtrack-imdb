begin read only;
set local statement_timeout='120s';
set local search_path=musicbrainz,public;
select json_build_object('group',g.gid,'title',g.name,'artist',c.name,'artist_id',a.gid,
 'year',m.first_release_date_year,'pending',g.edits_pending,'comment',g.comment,
 'imdb',array(select distinct u.url from l_release_group_url l join url u on u.id=l.entity1
  join link k on k.id=l.link where l.entity0=g.id and (k.link_type=97 or u.url ilike '%imdb.com/%')),
 'official',exists(select 1 from release r where r.release_group=g.id and r.status=1))
from release_group_secondary_type_join s join release_group g on g.id=s.release_group
join release_group_meta m on m.id=g.id join artist_credit c on c.id=g.artist_credit
join artist_credit_name n on n.artist_credit=c.id and n.position=0 join artist a on a.id=n.artist
where s.secondary_type=2 and g.type=1 and c.artist_count=1 and a.id<>89;
commit;
