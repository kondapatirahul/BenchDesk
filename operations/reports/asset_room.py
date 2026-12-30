"""Review current room-level equipment availability."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='asset_room',
    title='Room availability',
    description='Review current room-level equipment availability.',
    source='assets',
    roles=(
        'staff',
        'stock',
        'tech',
        'audit',
        'admin',
    ),
    dimension='Room',
    group=lambda row,ctx: label(row.get('room')),
    date_field='',
    include=None,
    metrics=(
        measure(
            'records',
            'Records',
            'count',
            lambda row,ctx: True,
        ),
        measure(
            'available',
            'Available records',
            'count',
            lambda row,ctx: row.get('status') == 'Available',
        ),
        measure(
            'loaned',
            'On loan records',
            'count',
            lambda row,ctx: row.get('status') == 'On loan',
        ),
        measure(
            'repair',
            'Under repair records',
            'count',
            lambda row,ctx: row.get('status') == 'Under repair',
        ),
    ),
))
