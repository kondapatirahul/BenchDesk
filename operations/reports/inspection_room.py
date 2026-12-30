"""Compare the expected location recorded at inspection."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='inspection_room',
    title='Inspection expected rooms',
    description='Compare the expected location recorded at inspection.',
    source='inspections',
    roles=(
        'stock',
        'audit',
        'admin',
    ),
    dimension='Room',
    group=lambda row,ctx: label(row.get('room')),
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
    ),
))
