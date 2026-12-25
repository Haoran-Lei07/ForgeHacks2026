INSERT INTO services(canonical_domain,display_name,coverage) VALUES
 ('notes.example','Notes Example','mapped'),('mail.example','Mail Example','mapped'),('drive.example','Drive Example','mapped')
 ON CONFLICT DO NOTHING;
INSERT INTO service_aliases(host,service_id,evidence_url)
 SELECT 'app.notes.example',id,'https://notes.example/about' FROM services WHERE canonical_domain='notes.example'
 ON CONFLICT DO NOTHING;
INSERT INTO watchlist(user_id,service_id)
 SELECT '00000000-0000-4000-8000-000000000001',id FROM services WHERE canonical_domain='mail.example'
 ON CONFLICT DO NOTHING;
