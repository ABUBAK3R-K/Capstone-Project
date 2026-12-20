insert into places(id,osm_id,name,category,subcategory,description,location,address,source)
                values (%(id)s,%(osm_id)s,%(name)s,%(category)s,%(subcategory)s,%(description)s,
                ST_SetSRID(ST_MakePoint(%(lon)s,%(lat)s),4326),%(address)s,'osm_seed')
                on conflict(osm_id) do update set name=excluded.name, category=excluded.category,
                subcategory=excluded.subcategory,description=excluded.description,location=excluded.location,
                address=excluded.address where places.source='osm_seed' returning id
