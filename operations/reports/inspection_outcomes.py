"""Compare expected and observed room evidence."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='inspection_outcomes',
    title='Inspection outcomes',
    description='Compare expected and observed room evidence.',
    source='inspections',
    roles=(
        'stock',
        'audit',
        'admin',
    ),
    dimension='Status',
    group=lambda row,ctx: label(row.get('status')),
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
