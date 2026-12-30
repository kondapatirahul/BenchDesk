"""Review inspection evidence by month."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='inspection_trend',
    title='Inspection volume trend',
    description='Review inspection evidence by month.',
    source='inspections',
    roles=(
        'stock',
        'audit',
        'admin',
    ),
    dimension='Inspection month',
    group=lambda row,ctx: month(row.get('inspected')),
    date_field='inspected',
    include=None,
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'matched',
            'Matched records',
            'count',
            lambda row,ctx: row.get('status') == 'Matched',
        ),
        measure(
            'mismatch',
            'Mismatch records',
            'count',
            lambda row,ctx: row.get('status') == 'Mismatch',
        ),
        measure(
            'unlocated',
            'No location records',
            'count',
            lambda row,ctx: row.get('status') == 'No location',
        ),
        measure(
            'match_rate',
            'Matched (%)',
            'rate',
            lambda row,ctx: row.get('status') == 'Matched',
        ),
    ),
))
