-- One row per metric in gold.player_season_per90 that gets a percentile: its family, its direction and a label.
-- higher_is_better = FALSE inverts the percentile, so 100 is always the best in the group (fewer fouls, fewer goals conceded).
-- applies_to says who is ranked on it: goalkeeper, outfield (every other group) or all.
-- passes_accuracy is left out: API-Football fills it for about 7% of players, with values that are neither a rate
-- nor a count (docs/data_sources.md). It stays in gold.player_season_per90 but gets no percentile.
-- Labels are in Portuguese for the report; metric names stay in English, as in the code.
CREATE OR REPLACE TABLE silver.metric_catalog AS
SELECT metric, metric_family, higher_is_better, label_pt, applies_to
FROM (VALUES
    ('goals_per90',                    'attacking',   TRUE , 'Gols por 90', 'outfield'),
    ('non_penalty_goals_per90',        'attacking',   TRUE , 'Gols sem pênalti por 90', 'outfield'),
    ('assists_per90',                  'attacking',   TRUE , 'Assistências por 90', 'outfield'),
    ('np_goal_contributions_per90',    'attacking',   TRUE , 'Participações em gols sem pênalti por 90', 'outfield'),
    ('shots_per90',                    'attacking',   TRUE , 'Finalizações por 90', 'outfield'),
    ('shots_on_target_per90',          'attacking',   TRUE , 'Finalizações no alvo por 90', 'outfield'),
    ('key_passes_per90',               'creation',    TRUE , 'Passes-chave por 90', 'outfield'),
    ('dribbles_successful_per90',      'creation',    TRUE , 'Dribles certos por 90', 'outfield'),
    ('fouls_drawn_per90',              'creation',    TRUE , 'Faltas sofridas por 90', 'outfield'),
    ('passes_per90',                   'passing',     TRUE , 'Passes por 90', 'all'),
    ('tackles_padj_per90',             'defending',   TRUE , 'Desarmes por 90 (ajustados pela posse)', 'outfield'),
    ('interceptions_padj_per90',       'defending',   TRUE , 'Interceptações por 90 (ajustadas pela posse)', 'outfield'),
    ('blocks_per90',                   'defending',   TRUE , 'Bloqueios por 90', 'outfield'),
    ('defensive_actions_padj_per90',   'defending',   TRUE , 'Ações defensivas por 90 (ajustadas pela posse)', 'outfield'),
    ('duels_won_per90',                'defending',   TRUE , 'Duelos ganhos por 90', 'outfield'),
    ('fouls_committed_per90',          'discipline',  FALSE, 'Faltas cometidas por 90', 'all'),
    ('saves_per90',                    'goalkeeping', TRUE , 'Defesas por 90', 'goalkeeper'),
    ('goals_conceded_per90',           'goalkeeping', FALSE, 'Gols sofridos por 90', 'goalkeeper'),
    ('shot_accuracy',                  'finishing',   TRUE , 'Precisão das finalizações', 'outfield'),
    ('np_goals_per_shot',              'finishing',   TRUE , 'Gols sem pênalti por finalização', 'outfield'),
    ('duel_win_rate',                  'defending',   TRUE , 'Taxa de duelos ganhos', 'outfield'),
    ('dribble_success_rate',           'creation',    TRUE , 'Taxa de dribles certos', 'outfield'),
    ('save_rate',                      'goalkeeping', TRUE , 'Defesas por chute no alvo', 'goalkeeper')
) AS m (metric, metric_family, higher_is_better, label_pt, applies_to);
