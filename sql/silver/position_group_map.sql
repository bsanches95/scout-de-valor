-- One row per source position: the position group it belongs to (config/scope.yaml, position_groups).
-- Transfermarkt detailed positions come first; API-Football broad positions are the fallback for unlinked players.
CREATE OR REPLACE TABLE silver.position_group_map AS
SELECT source, source_position, position_group
FROM (VALUES
    ('transfermarkt', 'Goalkeeper',         'goalkeeper'),
    ('transfermarkt', 'Centre-Back',        'centre_back'),
    ('transfermarkt', 'Left-Back',          'full_back'),
    ('transfermarkt', 'Right-Back',         'full_back'),
    ('transfermarkt', 'Defensive Midfield', 'defensive_midfielder'),
    ('transfermarkt', 'Central Midfield',   'midfielder'),
    ('transfermarkt', 'Attacking Midfield', 'midfielder'),
    ('transfermarkt', 'Left Midfield',      'winger'),
    ('transfermarkt', 'Right Midfield',     'winger'),
    ('transfermarkt', 'Left Winger',        'winger'),
    ('transfermarkt', 'Right Winger',       'winger'),
    ('transfermarkt', 'Second Striker',     'striker'),
    ('transfermarkt', 'Centre-Forward',     'striker'),
    ('transfermarkt', 'Defender',           'centre_back'),
    ('transfermarkt', 'Midfield',           'midfielder'),
    ('transfermarkt', 'Attack',             'striker'),
    ('api_football',  'Goalkeeper',         'goalkeeper'),
    ('api_football',  'Defender',           'centre_back'),
    ('api_football',  'Midfielder',         'midfielder'),
    ('api_football',  'Attacker',           'striker')
) AS m (source, source_position, position_group);
