"""Find equipment without registered rooms."""
from ..analytics import Report, measure, validate, label, month, days, duration, age_band, schedule_band

REPORT = validate(Report(
    key='asset_location_quality',
    title='Location data quality',
    description='Find equipment without registered rooms.',
    source='assets',
    roles=(
        'staff',
        'stock',
        'tech',
        'audit',
        'admin',
    ),
    dimension='Location coverage',
    group=lambda row,ctx: 'Room assigned' if row.get('room') else 'Room missing',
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
            'unlocated',
            'No room assigned',
            'count',
            lambda row,ctx: not row.get('room'),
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
    ),
))
